"""
Rasterdaten HYRAS-DE (DWD): Tageswerte auf 1-km-Gitter fuer ganz Deutschland, ab 1951.

Statt der naechsten Wetterstation (oft 15-25 km entfernt) wird die 1x1-km-Zelle
des Betriebsstandorts ausgewertet. HYRAS ist aus allen DWD-Stationen interpoliert,
mit Hoehe und Gelaende als Einflussgroessen.

Abruf ohne Gesamtdownload: Die NetCDF-Dateien (HDF5) sind in Bloecken von
40 Tagen x 178 x 133 km gespeichert. Gelesen werden nur die Bloecke der
Kachel, in der der Standort liegt (HTTP-Range). Daraus werden fuer ALLE Zellen
der Kachel die Jahreskennzahlen berechnet und gespeichert, so dass jeder weitere
Standort in derselben Region (z. B. ganz Unterfranken) sofort verfuegbar ist.

Erster Abruf einer Kachel: 1951 bis zum letzten vollen Jahr, ca. 1-3 Minuten.

Start:  python hyras.py 97421          (Postleitzahl)
        python hyras.py 50.0442 10.2267
"""

import datetime
import io
import json
import re
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from math import asin, cos, log, radians, sin, sqrt
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import requests

BASE = "https://opendata.dwd.de/climate_environment/CDC/grids_germany/daily/hyras_de"
VARIABLEN = {"tasmax": "air_temperature_max", "tasmin": "air_temperature_min",
             "pr": "precipitation"}
CACHE = Path(__file__).parent / "data_cache"
PLZ_DATEI = Path(__file__).parent / "daten" / "plz_de.txt"
ERSTES_JAHR = 1951

# Gitter (EPSG:3035, Zellmitten, 1 km) und Blockgroesse der Dateien
X0, Y0, ZELLE = 4021500.0, 2674500.0, 1000.0
ZEILEN, SPALTEN = 890, 665
BLOCK_T, BLOCK_Y, BLOCK_X = 40, 178, 133

# Kennzahl -> (Variable, Beschreibung). Definitionen nach DWD-Klimakenntagen.
KENNZAHLEN = {
    "hitzetage":         ("tasmax", "Tagesmaximum >= 30 °C (Heißer Tag)"),
    "sommertage":        ("tasmax", "Tagesmaximum >= 25 °C (Sommertag)"),
    "hitzewellentage":   ("tasmax", "Tage in Folgen von mind. 3 Tagen >= 30 °C"),
    "eistage":           ("tasmax", "Tagesmaximum < 0 °C (Eistag)"),
    "frosttage":         ("tasmin", "Tagesminimum < 0 °C (Frosttag)"),
    "tropennaechte":     ("tasmin", "Tagesminimum >= 20 °C (Tropennacht)"),
    "starkregentage":    ("pr", "Tagessumme >= 20 mm"),
    "extremregentage":   ("pr", "Tagessumme >= 30 mm"),
    "max_tagesregen_mm": ("pr", "Größte Tagessumme des Jahres"),
}


# ----------------------------------------------------------------------
# Koordinaten
# ----------------------------------------------------------------------
def laea(lat, lon):
    """WGS84/ETRS89 -> ETRS89-LAEA (EPSG:3035), Formeln nach Snyder (1987)."""
    a, f = 6378137.0, 1 / 298.257222101
    e2 = f * (2 - f)
    e = sqrt(e2)

    def q(phi):
        s = sin(phi)
        return (1 - e2) * (s / (1 - e2 * s * s) - log((1 - e * s) / (1 + e * s)) / (2 * e))

    phi0, lam0 = radians(52.0), radians(10.0)
    phi, lam = radians(lat), radians(lon)
    qp = q(radians(90.0))
    rq = a * sqrt(qp / 2)
    b1, b = asin(q(phi0) / qp), asin(q(phi) / qp)
    m1 = cos(phi0) / sqrt(1 - e2 * sin(phi0) ** 2)
    d = a * m1 / (rq * cos(b1))
    bb = rq * sqrt(2 / (1 + sin(b1) * sin(b) + cos(b1) * cos(b) * cos(lam - lam0)))
    x = 4321000.0 + bb * d * cos(b) * sin(lam - lam0)
    y = 3210000.0 + (bb / d) * (cos(b1) * sin(b) - sin(b1) * cos(b) * cos(lam - lam0))
    return x, y


def zelle(lat, lon):
    """(Zeile, Spalte) der 1-km-Zelle, die den Punkt enthaelt."""
    x, y = laea(lat, lon)
    i, j = round((y - Y0) / ZELLE), round((x - X0) / ZELLE)
    if not (0 <= i < ZEILEN and 0 <= j < SPALTEN):
        raise ValueError("Standort liegt außerhalb des HYRAS-Gebiets (Deutschland).")
    return i, j


def finde_ort(eingabe):
    """Postleitzahl oder Ortsname -> dict mit plz, ort, kreis, lat, lon.

    Quelle: GeoNames (CC BY 4.0). Bei mehreren Treffern der erste.
    """
    spalten = ["land", "plz", "ort", "bundesland", "bl", "bezirk", "_", "kreis", "_2",
               "lat", "lon", "genau"]
    df = pd.read_csv(PLZ_DATEI, sep="\t", header=None, names=spalten, dtype={"plz": str})
    text = str(eingabe).strip()
    if re.fullmatch(r"\d{5}", text):
        treffer = df[df["plz"] == text]
    else:
        treffer = df[df["ort"].str.lower() == text.lower()]
        if treffer.empty:
            treffer = df[df["ort"].str.lower().str.startswith(text.lower())]
    if treffer.empty:
        raise ValueError(f"Postleitzahl oder Ort '{text}' nicht gefunden.")
    t = treffer.iloc[0]
    # mehrere Orte unter einer PLZ: Mittelpunkt verwenden
    if re.fullmatch(r"\d{5}", text):
        lat, lon = treffer["lat"].mean(), treffer["lon"].mean()
    else:
        lat, lon = t["lat"], t["lon"]
    return {"plz": t["plz"], "ort": t["ort"], "kreis": t["kreis"], "bundesland": t["bundesland"],
            "lat": round(float(lat), 4), "lon": round(float(lon), 4)}


# ----------------------------------------------------------------------
# Dateien und Bloecke lesen
# ----------------------------------------------------------------------
class _RangeDatei(io.RawIOBase):
    """Nur-Lese-Datei ueber HTTP-Range mit Blockcache, fuer die HDF5-Metadaten."""

    BLOCK = 256 * 1024

    def __init__(self, url, sitzung):
        self.url, self.s, self.pos, self.cache = url, sitzung, 0, {}
        self.groesse = int(sitzung.head(url, timeout=60).headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, pos, whence=0):
        self.pos = {0: pos, 1: self.pos + pos, 2: self.groesse + pos}[whence]
        return self.pos

    def _block(self, n):
        if n not in self.cache:
            von = n * self.BLOCK
            bis = min(von + self.BLOCK, self.groesse) - 1
            r = self.s.get(self.url, headers={"Range": f"bytes={von}-{bis}"}, timeout=120)
            r.raise_for_status()
            self.cache[n] = r.content
        return self.cache[n]

    def readinto(self, puffer):
        ende = min(self.pos + len(puffer), self.groesse)
        teile, p = [], self.pos
        while p < ende:
            blk = self._block(p // self.BLOCK)
            off = p % self.BLOCK
            stueck = blk[off:off + (ende - p)]
            teile.append(stueck)
            p += len(stueck)
        daten = b"".join(teile)
        puffer[:len(daten)] = daten
        self.pos = ende
        return len(daten)


def dateiliste():
    """{variable: {jahr: dateiname}} mit der neuesten Version je Jahr."""
    liste = {}
    for var, ordner in VARIABLEN.items():
        html = requests.get(f"{BASE}/{ordner}/", timeout=60).text
        dateien = {}
        for name, jahr, ver in re.findall(rf'href="({var}_hyras_1_(\d{{4}})_v([\d-]+)_de\.nc)"', html):
            schluessel = tuple(int(v) for v in ver.split("-"))
            if int(jahr) not in dateien or schluessel > dateien[int(jahr)][0]:
                dateien[int(jahr)] = (schluessel, name)
        liste[var] = {j: n for j, (_, n) in dateien.items()}
    return liste


def _lauflaenge_mind(b, n=3):
    """Tage, die in einer Folge von mindestens n True-Tagen liegen (Achse 0 = Zeit)."""
    fenster = np.ones_like(b[: len(b) - n + 1])
    for k in range(n):
        fenster &= b[k:len(b) - n + 1 + k]
    drin = np.zeros_like(b)
    for k in range(n):
        drin[k:len(b) - n + 1 + k] |= fenster
    return drin.sum(axis=0)


def kennzahlen_aus_tagen(var, werte):
    """Tageswerte (Tage, ...) einer Variable -> Jahreskennzahlen je Zelle."""
    with np.errstate(invalid="ignore"):
        if var == "tasmax":
            heiss = werte >= 30
            return {"hitzetage": heiss.sum(0), "sommertage": (werte >= 25).sum(0),
                    "hitzewellentage": _lauflaenge_mind(heiss), "eistage": (werte < 0).sum(0)}
        if var == "tasmin":
            return {"frosttage": (werte < 0).sum(0), "tropennaechte": (werte >= 20).sum(0)}
        # Zellen ausserhalb Deutschlands sind komplett NaN -> fmax statt nanmax (ohne Warnung)
        return {"starkregentage": (werte >= 20).sum(0), "extremregentage": (werte >= 30).sum(0),
                "max_tagesregen_mm": np.fmax.reduce(werte, axis=0)}


def lies_kachel_jahr(var, jahr, name, kachel):
    """Alle Tageswerte einer Kachel fuer ein Jahr -> Jahreskennzahlen je Zelle.

    Laeuft in einem eigenen Prozess (h5py ist nicht parallel nutzbar).
    """
    url = f"{BASE}/{VARIABLEN[var]}/{name}"
    ky, kx = kachel
    with requests.Session() as s:
        with h5py.File(_RangeDatei(url, s), "r") as h:
            d = h[var]
            tage = d.shape[0]
            skala = float(d.attrs.get("scale_factor", [1.0])[0])
            versatz = float(d.attrs.get("add_offset", [0.0])[0])
            fuellwert = d.attrs.get("_FillValue", [None])[0]
            typ = d.dtype
            bloecke = [d.id.get_chunk_info_by_coord((t, ky * BLOCK_Y, kx * BLOCK_X))
                       for t in range(0, tage, BLOCK_T)]

        def hole(info):
            r = s.get(url, timeout=120, headers={
                "Range": f"bytes={info.byte_offset}-{info.byte_offset + info.size - 1}"})
            r.raise_for_status()
            roh = np.frombuffer(zlib.decompress(r.content), dtype=typ.newbyteorder("<")
                                if typ.byteorder == "=" else typ)
            return roh.reshape(BLOCK_T, BLOCK_Y, BLOCK_X)

        with ThreadPoolExecutor(len(bloecke)) as pool:
            roh = np.concatenate(list(pool.map(hole, bloecke)))[:tage]

    werte = roh.astype(np.float32)
    if fuellwert is not None:
        werte[roh == fuellwert] = np.nan
    werte[werte <= -999] = np.nan
    werte = werte * skala + versatz
    return var, jahr, kennzahlen_aus_tagen(var, werte)


# ----------------------------------------------------------------------
# Kachel-Cache
# ----------------------------------------------------------------------
def _cache_datei(kachel):
    return CACHE / f"hyras_kachel_{kachel[0]}_{kachel[1]}.npz"


def lade_kachel(kachel, fortschritt=None, prozesse=8):
    """Jahreskennzahlen aller Zellen einer Kachel: {kennzahl: Array (Jahre, 178, 133)}.

    Liegt die Kachel im Cache und fehlt kein abgeschlossenes Jahr, wird nichts geladen.
    fortschritt(erledigt, gesamt) wird beim Laden aufgerufen.
    """
    CACHE.mkdir(exist_ok=True)
    datei = _cache_datei(kachel)
    vorhanden = None
    if datei.exists():
        with np.load(datei) as z:
            vorhanden = {k: z[k] for k in z.files}

    letztes_jahr = datetime.date.today().year - 1
    if vorhanden is not None and int(vorhanden["jahre"][-1]) >= letztes_jahr:
        return vorhanden
    try:
        liste = dateiliste()
    except requests.RequestException:
        if vorhanden is not None:
            return vorhanden            # ohne Netz: alter Stand
        raise
    jahre = [j for j in range(ERSTES_JAHR, letztes_jahr + 1)
             if all(j in liste[v] for v in VARIABLEN)]
    if vorhanden is not None and int(vorhanden["jahre"][-1]) >= jahre[-1]:
        return vorhanden

    alt = set(vorhanden["jahre"].tolist()) if vorhanden is not None else set()
    auftraege = [(v, j, liste[v][j], kachel) for j in jahre if j not in alt for v in VARIABLEN]
    ergebnis = {k: np.full((len(jahre), BLOCK_Y, BLOCK_X), np.nan, np.float32) for k in KENNZAHLEN}
    if vorhanden is not None:
        for k in KENNZAHLEN:
            for n, j in enumerate(vorhanden["jahre"]):
                if j in jahre:
                    ergebnis[k][jahre.index(int(j))] = vorhanden[k][n]

    with ProcessPoolExecutor(prozesse) as pool:
        laufend = [pool.submit(lies_kachel_jahr, *a) for a in auftraege]
        for n, f in enumerate(laufend, 1):
            _, jahr, werte = f.result()
            for k, w in werte.items():
                ergebnis[k][jahre.index(jahr)] = w
            if fortschritt:
                fortschritt(n, len(laufend))

    ergebnis["jahre"] = np.array(jahre)
    np.savez_compressed(datei, **ergebnis)
    return ergebnis


def jahreswerte(lat, lon, fortschritt=None):
    """Jahreskennzahlen der 1-km-Zelle am Standort.

    Rueckgabe: (Zelle als dict, DataFrame mit Index 'jahr' und einer Spalte je Kennzahl)
    """
    i, j = zelle(lat, lon)
    kachel = (i // BLOCK_Y, j // BLOCK_X)
    daten = lade_kachel(kachel, fortschritt)
    yi, xj = i % BLOCK_Y, j % BLOCK_X
    werte = pd.DataFrame({k: daten[k][:, yi, xj].astype(float) for k in KENNZAHLEN},
                         index=pd.Index(daten["jahre"].astype(int), name="jahr"))
    if werte["hitzetage"].isna().all():
        raise ValueError("Für diesen Standort liegen keine HYRAS-Werte vor (außerhalb Deutschlands?).")
    info = {"quelle": "DWD HYRAS-DE v6, 1-km-Raster", "zeile": i, "spalte": j,
            "kachel": list(kachel), "von": int(werte.index.min()), "bis": int(werte.index.max())}
    return info, werte


def region(lat, lon, radius_km=25, fortschritt=None):
    """Kennzahlen aller Zellen im Umkreis (fuer Vergleich mit der Umgebung / Perzentile).

    Rueckgabe: {kennzahl: Array (Jahre, Zellen)}, nur Zellen derselben Kachel.
    """
    i, j = zelle(lat, lon)
    daten = lade_kachel((i // BLOCK_Y, j // BLOCK_X), fortschritt)
    yi, xj = i % BLOCK_Y, j % BLOCK_X
    yy, xx = np.mgrid[0:BLOCK_Y, 0:BLOCK_X]
    maske = (yy - yi) ** 2 + (xx - xj) ** 2 <= radius_km ** 2
    return {k: daten[k][:, maske] for k in KENNZAHLEN} | {"jahre": daten["jahre"]}


if __name__ == "__main__":
    args = sys.argv[1:] or ["97070"]
    if len(args) >= 2:
        ort = {"lat": float(args[0]), "lon": float(args[1])}
    else:
        ort = finde_ort(args[0])
    info, w = jahreswerte(ort["lat"], ort["lon"],
                          lambda n, g: print(f"\r{n}/{g}", end="", file=sys.stderr))
    print(file=sys.stderr)
    print(json.dumps({"ort": ort, "zelle": info}, ensure_ascii=False, indent=2))
    print(w.groupby((w.index // 10) * 10).mean().round(1).to_string())
