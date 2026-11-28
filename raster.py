"""
Schnelle Standortdaten: Jahresraster des DWD (1 km) fuer ganz Deutschland.

Der DWD veroeffentlicht je Jahr fertig gezaehlte 1-km-Raster, z. B. heisse Tage
(Tmax >= 30 °C), Frosttage (Tmin < 0 °C) und Tage mit >= 20 mm Niederschlag.
Alle Jahre ab 1951 werden einmal geladen (wenige MB je Kennzahl, einige Sekunden)
und als .npy-Datei im data_cache abgelegt. Danach ist jede Adresse in Deutschland
ein einfacher Zugriff auf die Datei (unter 1 ms, kaum Arbeitsspeicher).

Quelle: DWD Climate Data Center, grids_germany/annual (Open Data, CC BY 4.0).
Methode laut DWD: Hoehenregression und inverse Distanzgewichtung aus Stationswerten.
Kleinraeumige Effekte (Stadtwaerme, Kaltluftseen) bildet das Raster nicht ab.

Kennzahlen, die es nur als Tageswerte gibt (Hitzewellentage, Tropennaechte,
groesste Tagessumme), kommen aus hyras.py, aber nur wenn die Kachel dort schon im
Cache liegt. Sonst bleiben sie leer, damit nichts langsam wird.

Start:  python raster.py 49.7913 9.9534
"""

import datetime
import gzip
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from pyproj import Transformer

BASE = "https://opendata.dwd.de/climate_environment/CDC/grids_germany/annual"
CACHE = Path(__file__).parent / "data_cache" / "raster"
ERSTES_JAHR = 1951
NODATA = -999

# Kennzahl -> Ordner der DWD-Jahresraster
RASTER = {
    "hitzetage": "hot_days",               # Tmax >= 30 °C
    "sommertage": "summer_days",           # Tmax >= 25 °C
    "eistage": "ice_days",                 # Tmax < 0 °C
    "frosttage": "frost_days",             # Tmin < 0 °C
    "starkregentage": "precipGE20mm_days",
    "extremregentage": "precipGE30mm_days",
}
NUR_TAGESWERTE = ("hitzewellentage", "tropennaechte", "max_tagesregen_mm")

_GK3 = Transformer.from_crs(4326, 31467, always_xy=True)   # WGS84 -> Gauss-Krueger Zone 3
_sperre = threading.Lock()
_daten = None          # {"meta": dict, kennzahl: np.memmap (Jahre, Zeilen, Spalten)}


# ----------------------------------------------------------------------
# Laden und Cache
# ----------------------------------------------------------------------
def _dateien(sitzung, ordner):
    """{Jahr: Dateiname} fuer einen Raster-Ordner."""
    html = sitzung.get(f"{BASE}/{ordner}/", timeout=30).text
    treffer = re.findall(rf'href="(grids_germany_annual_{ordner}_(\d{{4}})_17\.asc\.gz)"', html)
    return {int(jahr): name for name, jahr in treffer if int(jahr) >= ERSTES_JAHR}


def _lies_asc(roh):
    """ESRI-ASCII-Raster (gzip) -> (Kopf, int32-Array)."""
    zeilen = gzip.decompress(roh).decode("latin-1").split("\n", 6)
    kopf = {z.split()[0].upper(): float(z.split()[1]) for z in zeilen[:6]}
    werte = np.array(zeilen[6].split(), dtype=np.int32)
    return kopf, werte.reshape(int(kopf["NROWS"]), int(kopf["NCOLS"]))


def _baue(fortschritt=None):
    """Alle Jahresraster laden und als .npy plus meta.json speichern."""
    CACHE.mkdir(parents=True, exist_ok=True)
    with requests.Session() as s:
        listen = {k: _dateien(s, o) for k, o in RASTER.items()}
        jahre = sorted(set.intersection(*(set(l) for l in listen.values())))
        if not jahre:
            raise RuntimeError("Keine DWD-Jahresraster gefunden.")
        auftraege = [(k, j) for k in RASTER for j in jahre]

        def hole(auftrag):
            k, j = auftrag
            r = s.get(f"{BASE}/{RASTER[k]}/{listen[k][j]}", timeout=60)
            r.raise_for_status()
            return k, j, *_lies_asc(r.content)

        ergebnisse = []
        with ThreadPoolExecutor(16) as pool:
            for n, e in enumerate(pool.map(hole, auftraege), 1):
                ergebnisse.append(e)
                if fortschritt:                  # im Hauptthread, damit Streamlit es anzeigt
                    fortschritt(n, len(auftraege))

    kopf = ergebnisse[0][2]
    meta = {"jahre": jahre, "kopf": kopf, "typen": {}, "geprueft": time.time()}
    for k in RASTER:
        stapel = np.stack([w for kk, j, kp, w in sorted(ergebnisse, key=lambda e: e[1])
                           if kk == k])
        if any(kp != kopf for kk, _, kp, _ in ergebnisse if kk == k):
            raise RuntimeError(f"Raster {k} hat ein anderes Gitter.")
        gueltig = stapel[stapel != NODATA]
        typ = np.uint8 if gueltig.size and gueltig.max() < 255 else np.int16
        fehlt = 255 if typ == np.uint8 else -1
        stapel = np.where(stapel == NODATA, fehlt, stapel).astype(typ)
        tmp = CACHE / f"{k}.tmp.npy"
        np.save(tmp, stapel)
        tmp.replace(CACHE / f"{k}.npy")
        meta["typen"][k] = {"dtype": np.dtype(typ).name, "fehlt": fehlt}
    tmp = CACHE / "meta.tmp.json"
    tmp.write_text(json.dumps(meta))
    tmp.replace(CACHE / "meta.json")            # zuletzt: erst jetzt gilt der Cache als fertig


def _aktuell(meta):
    """Fehlt ein abgeschlossenes Jahr, das der DWD inzwischen haben koennte?"""
    letztes = datetime.date.today().year - 1
    return meta["jahre"][-1] >= letztes or time.time() - meta.get("geprueft", 0) < 24 * 3600


def lade(fortschritt=None):
    """Raster bereitstellen (einmal je Prozess). Ohne Netz gilt der alte Stand."""
    global _daten
    with _sperre:
        if _daten is not None:
            return _daten
        datei = CACHE / "meta.json"
        meta = json.loads(datei.read_text()) if datei.exists() else None
        if meta is None or not _aktuell(meta):
            try:
                _baue(fortschritt)
                meta = json.loads(datei.read_text())
            except Exception:
                if meta is None:
                    raise
                meta["geprueft"] = time.time()          # alten Stand weiter nutzen
        _daten = {"meta": meta}
        for k in RASTER:
            _daten[k] = np.load(CACHE / f"{k}.npy", mmap_mode="r")
        return _daten


def vorbereiten():
    """Im Hintergrund laden, damit die erste Adresse nicht warten muss."""
    threading.Thread(target=lambda: _versuche(lade), daemon=True).start()


def _versuche(f):
    try:
        f()
    except Exception:
        pass                                     # Fehler zeigt spaeter jahreswerte()


# ----------------------------------------------------------------------
# Abfrage
# ----------------------------------------------------------------------
def zelle(lat, lon, kopf):
    """Zeile und Spalte der 1-km-Zelle (erste Zeile = Norden)."""
    x, y = _GK3.transform(lon, lat)
    spalte = int((x - kopf["XLLCORNER"]) // kopf["CELLSIZE"])
    zeile = int(kopf["NROWS"]) - 1 - int((y - kopf["YLLCORNER"]) // kopf["CELLSIZE"])
    if not (0 <= zeile < kopf["NROWS"] and 0 <= spalte < kopf["NCOLS"]):
        raise ValueError("Der Standort liegt außerhalb des DWD-Rasters für Deutschland.")
    return zeile, spalte


def umriss(lat, lon):
    """Ecken der 1-km-Zelle als [[lon, lat], ...] fuer die Karte; None, solange das Raster laedt."""
    try:
        if _daten is None and not (CACHE / "meta.json").exists():
            return None
        kopf = lade()["meta"]["kopf"]
        zeile, spalte = zelle(lat, lon, kopf)
    except Exception:
        return None
    x0 = kopf["XLLCORNER"] + spalte * kopf["CELLSIZE"]
    y0 = kopf["YLLCORNER"] + (kopf["NROWS"] - 1 - zeile) * kopf["CELLSIZE"]
    zurueck = Transformer.from_crs(31467, 4326, always_xy=True)
    d = kopf["CELLSIZE"]
    return [list(zurueck.transform(x, y)) for x, y in
            [(x0, y0), (x0 + d, y0), (x0 + d, y0 + d), (x0, y0 + d)]]


def _tageswerte_aus_cache(lat, lon):
    """Nur-Tageswert-Kennzahlen aus hyras.py, falls die Kachel schon geladen ist."""
    try:
        import hyras
        i, j = hyras.zelle(lat, lon)
        kachel = (i // hyras.BLOCK_Y, j // hyras.BLOCK_X)
        if not hyras._cache_datei(kachel).exists():
            return None
        with np.load(hyras._cache_datei(kachel)) as z:
            yi, xj = i % hyras.BLOCK_Y, j % hyras.BLOCK_X
            return pd.DataFrame({k: z[k][:, yi, xj].astype(float) for k in NUR_TAGESWERTE},
                                index=pd.Index(z["jahre"].astype(int), name="jahr"))
    except Exception:
        return None


def jahreswerte(lat, lon, fortschritt=None):
    """Jahreskennzahlen der 1-km-Zelle am Standort (wie hyras.jahreswerte).

    Rueckgabe: (Zelle als dict, DataFrame mit Index 'jahr' und einer Spalte je Kennzahl)
    """
    daten = lade(fortschritt)
    meta = daten["meta"]
    zeile, spalte = zelle(lat, lon, meta["kopf"])
    werte = {}
    for k in RASTER:
        reihe = np.asarray(daten[k][:, zeile, spalte]).astype(float)
        reihe[reihe == meta["typen"][k]["fehlt"]] = np.nan
        werte[k] = reihe
    df = pd.DataFrame(werte, index=pd.Index(meta["jahre"], name="jahr"))
    if df["hitzetage"].isna().all():
        raise ValueError("Für diesen Standort liegen keine DWD-Rasterwerte vor "
                         "(außerhalb Deutschlands?).")
    extra = _tageswerte_aus_cache(lat, lon)
    for k in NUR_TAGESWERTE:
        df[k] = extra[k].reindex(df.index) if extra is not None else np.nan
    info = {"quelle": "DWD-Jahresraster 1 km", "zeile": zeile, "spalte": spalte,
            "von": int(df.index.min()), "bis": int(df.index.max())}
    return info, df


if __name__ == "__main__":
    lat, lon = (float(x) for x in (sys.argv[1:3] or ["49.7913", "9.9534"]))
    t = time.time()
    lade(lambda n, g: print(f"\r{n}/{g}", end="", file=sys.stderr))
    print(f"\nbereit nach {time.time() - t:.1f} s", file=sys.stderr)
    t = time.time()
    info, w = jahreswerte(lat, lon)
    print(f"Abfrage {1000 * (time.time() - t):.1f} ms", file=sys.stderr)
    print(json.dumps(info, ensure_ascii=False))
    print(w.groupby((w.index // 10) * 10).mean().round(1).to_string())
