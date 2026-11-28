"""
Klimadaten-Analyse (Layer 1): DWD-Tageswerte -> Kennzahlen und Trends.

Ohne Oberflaeche, damit App, Bericht und spaeter ein KI-Berater dieselben
Zahlen verwenden.

Datenquelle standardmaessig: DWD-Jahresraster (1 km ab 1951, siehe raster.py);
nur Tageswert-Kennzahlen aus DWD HYRAS-DE (hyras.py).
Die Stationsfunktionen bleiben fuer den Vergleich mit Messwerten erhalten.

Start:  python klimadaten.py 97421        (Postleitzahl oder Ortsname)
"""

import hashlib
import io
import json
import re
import sys
import time
import zipfile
from math import asin, cos, erfc, radians, sin, sqrt
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import hyras
import raster

BASE = ("https://opendata.dwd.de/climate_environment/CDC/"
        "observations_germany/climate/daily/kl")
STATIONSLISTE = f"{BASE}/historical/KL_Tageswerte_Beschreibung_Stationen.txt"
CACHE = Path(__file__).parent / "data_cache"

HITZE_AB = 30.0        # Tagesmaximum >= 30 °C
FROST_UNTER = 0.0      # Tagesminimum < 0 °C
STARKREGEN_AB = 20.0   # Tagessumme >= 20 mm
MIN_TAGE = 350         # Messtage, ab denen ein Jahr zaehlt
REFERENZ = (1961, 1990)
MIN_JAHRE = 25         # gueltige Jahre je 30-Jahre-Zeitraum

# Kennzahl -> benoetigte DWD-Spalte
KENNZAHLEN = {
    "hitzetage": "TXK",
    "frosttage": "TNK",
    "starkregentage": "RSK",
    "max_tagesregen_mm": "RSK",
}


# ----------------------------------------------------------------------
# Daten laden
# ----------------------------------------------------------------------
def hole(url, max_alter_h=24):
    """Download mit Datei-Cache. Ohne Netz wird der alte Stand verwendet."""
    CACHE.mkdir(exist_ok=True)
    datei = CACHE / (hashlib.sha1(url.encode()).hexdigest()[:12] + "_" + url.rstrip("/").split("/")[-1])
    if datei.exists() and time.time() - datei.stat().st_mtime < max_alter_h * 3600:
        return datei.read_bytes()
    try:
        antwort = requests.get(url, timeout=120)
        antwort.raise_for_status()
    except requests.RequestException:
        if datei.exists():
            return datei.read_bytes()
        raise
    datei.write_bytes(antwort.content)
    return antwort.content


def entfernung_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


def lies_stationen(text):
    muster = re.compile(
        r"^(\d{5})\s+(\d{8})\s+(\d{8})\s+(-?\d+)\s+"
        r"(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(.+?)\s{2,}(\S+)"
    )
    zeilen = []
    for zeile in text.splitlines():
        t = muster.match(zeile)
        if t:
            zeilen.append({
                "id": t[1], "von": pd.Timestamp(t[2]), "bis": pd.Timestamp(t[3]),
                "hoehe_m": int(t[4]), "lat": float(t[5]), "lon": float(t[6]),
                "name": t[7].strip(), "land": t[8],
            })
    if not zeilen:
        raise RuntimeError("Stationsliste nicht lesbar (Format geaendert?).")
    return pd.DataFrame(zeilen)


def kandidaten(stationen, lat, lon):
    """Aktive Stationen mit Daten seit Beginn des Referenzzeitraums, naechste zuerst."""
    aktiv = stationen["bis"] >= stationen["bis"].max() - pd.Timedelta(days=90)
    lang = stationen["von"] <= pd.Timestamp(REFERENZ[0], 1, 1)
    k = stationen[aktiv & lang].copy()
    k["km"] = [entfernung_km(lat, lon, a, o) for a, o in zip(k["lat"], k["lon"])]
    return k.sort_values("km")


def _lies_zip(inhalt):
    with zipfile.ZipFile(io.BytesIO(inhalt)) as z:
        name = next(n for n in z.namelist() if n.startswith("produkt_"))
        with z.open(name) as f:
            df = pd.read_csv(f, sep=";", skipinitialspace=True)
    df.columns = df.columns.str.strip()
    return df.replace(-999, np.nan)


def lade_tageswerte(station_id):
    """historical + recent zusammenfuehren; bei Ueberschneidung gilt historical."""
    index = hole(f"{BASE}/historical/").decode("latin-1")
    treffer = re.search(rf"tageswerte_KL_{station_id}_\d+_\d+_hist\.zip", index)
    if not treffer:
        raise RuntimeError(f"Keine historischen Daten fuer Station {station_id}.")
    teile = [
        _lies_zip(hole(f"{BASE}/historical/{treffer[0]}")),
        _lies_zip(hole(f"{BASE}/recent/tageswerte_KL_{station_id}_akt.zip")),
    ]
    df = pd.concat(teile, ignore_index=True)
    df["datum"] = pd.to_datetime(df["MESS_DATUM"].astype(str), format="%Y%m%d")
    df = df.drop_duplicates("datum", keep="first").sort_values("datum")
    return df[["datum", "TXK", "TNK", "RSK"]].reset_index(drop=True)


# ----------------------------------------------------------------------
# Auswertung
# ----------------------------------------------------------------------
def jahreswerte(df, hitze=HITZE_AB, regen=STARKREGEN_AB, min_tage=MIN_TAGE):
    """Kennzahlen je abgeschlossenem Jahr. Zu lueckenhafte Werte sind NaN."""
    ende = df["datum"].max()
    letztes_jahr = ende.year if (ende.month, ende.day) == (12, 31) else ende.year - 1
    df = df[df["datum"].dt.year <= letztes_jahr]
    g = df.groupby(df["datum"].dt.year)
    werte = pd.DataFrame({
        "hitzetage": g["TXK"].agg(lambda s: (s >= hitze).sum()),
        "frosttage": g["TNK"].agg(lambda s: (s < FROST_UNTER).sum()),
        "starkregentage": g["RSK"].agg(lambda s: (s >= regen).sum()),
        "max_tagesregen_mm": g["RSK"].max(),
    }).astype(float)
    anzahl = g[["TXK", "TNK", "RSK"]].count()
    for name, spalte in KENNZAHLEN.items():
        werte.loc[anzahl[spalte] < min_tage, name] = np.nan
    werte.index.name = "jahr"
    return werte


def trend(reihe):
    """Sen-Steigung je Jahrzehnt und Mann-Kendall-Test (zweiseitig).

    Robust gegen Ausreisser. Autokorrelation wird nicht beruecksichtigt.
    """
    r = reihe.dropna()
    x, y = r.index.to_numpy(float), r.to_numpy(float)
    n = len(y)
    if n < 20:
        return None
    i, j = np.triu_indices(n, 1)
    dy = y[j] - y[i]
    steigung = float(np.median(dy / (x[j] - x[i])) * 10)
    s = np.sign(dy).sum()
    _, bindungen = np.unique(y, return_counts=True)
    varianz = (n * (n - 1) * (2 * n + 5)
               - (bindungen * (bindungen - 1) * (2 * bindungen + 5)).sum()) / 18
    z = (s - np.sign(s)) / sqrt(varianz) if varianz > 0 else 0.0
    p = float(erfc(abs(z) / sqrt(2)))
    return {"pro_jahrzehnt": round(steigung, 2), "p_wert": round(p, 4), "signifikant": p < 0.05}


def zusammenfassung(werte, referenz=REFERENZ, aktuell=None):
    """Vergleich zweier Zeitraeume, Jahrzehnte und Trend je Kennzahl.

    aktuell: Standard sind die letzten 30 abgeschlossenen Jahre.
    Trend und Jahrzehnte: vom Beginn des Referenzzeitraums bis zum Ende von aktuell.
    """
    if aktuell is None:
        ende = int(werte.index.max())
        aktuell = (ende - 29, ende)
    seit = werte.loc[referenz[0]:aktuell[1]]
    ergebnis = {}
    for name in werte.columns:
        a = werte.loc[referenz[0]:referenz[1], name].dropna()
        b = werte.loc[aktuell[0]:aktuell[1], name].dropna()
        dekaden = seit[name].groupby((seit.index // 10) * 10).agg(["mean", "count"])
        ergebnis[name] = {
            "referenz": round(float(a.mean()), 1),
            "aktuell": round(float(b.mean()), 1),
            "veraenderung": round(float(b.mean() - a.mean()), 1),
            "jahre_referenz": len(a),
            "jahre_aktuell": len(b),
            # angebrochene Jahrzehnte: Anzahl Jahre mit angeben
            "jahrzehnte": {f"{d}er": {"mittel": round(float(z["mean"]), 1), "jahre": int(z["count"])}
                           for d, z in dekaden.iterrows() if z["count"] > 0},
            "trend": trend(seit[name]),
        }
    return {"referenzzeitraum": tuple(referenz), "aktueller_zeitraum": tuple(aktuell),
            "kennzahlen": ergebnis}


def lade_standort(lat, lon, versuche=5):
    """Naechste Station mit ausreichender Datenlage und ihre Tageswerte.

    Ausreichend: je Kennzahl mindestens MIN_JAHRE gueltige Jahre im
    Referenzzeitraum und in den letzten 30 Jahren.
    Rueckgabe: (Station als dict, Tageswerte als DataFrame)
    """
    stationen = lies_stationen(hole(STATIONSLISTE).decode("latin-1"))
    verworfen = []
    for _, s in kandidaten(stationen, lat, lon).head(versuche).iterrows():
        try:
            daten = lade_tageswerte(s["id"])
        except (RuntimeError, requests.RequestException) as fehler:
            verworfen.append(f"{s['name']}: {fehler}")
            continue
        z = zusammenfassung(jahreswerte(daten))
        if all(min(k["jahre_referenz"], k["jahre_aktuell"]) >= MIN_JAHRE
               for k in z["kennzahlen"].values()):
            station = {"id": s["id"], "name": s["name"], "hoehe_m": int(s["hoehe_m"]),
                       "lat": float(s["lat"]), "lon": float(s["lon"]),
                       "entfernung_km": round(float(s["km"]), 1),
                       "von": int(s["von"].year), "bis": int(s["bis"].year),
                       "daten_bis": str(daten["datum"].max().date()),
                       "verworfene_stationen": verworfen}
            return station, daten
        verworfen.append(f"{s['name']}: zu grosse Datenluecken")
    raise RuntimeError("Keine Station mit ausreichender Datenlage gefunden. " + "; ".join(verworfen))


def analysiere(eingabe, referenz=REFERENZ, aktuell=None, fortschritt=None):
    """Standortgenaue Auswertung: PLZ oder Ort -> 1-km-Rasterzelle (DWD-Jahresraster, ab 1951).

    Rueckgabe: (Ergebnis als JSON-faehiges dict, Jahreswerte als DataFrame)
    """
    ort = hyras.finde_ort(eingabe)
    zelle, werte = raster.jahreswerte(ort["lat"], ort["lon"], fortschritt)
    ergebnis = {
        "ort": ort,
        "zelle": zelle,
        "definitionen": {k: d for k, (_, d) in hyras.KENNZAHLEN.items()},
        **zusammenfassung(werte, referenz, aktuell),
    }
    return ergebnis, werte


def analysiere_station(lat, lon, hitze=HITZE_AB, regen=STARKREGEN_AB, referenz=REFERENZ, aktuell=None):
    """Nur zum Vergleich: naechste DWD-Station waehlen und auswerten.

    Rueckgabe: (Ergebnis als JSON-faehiges dict, Jahreswerte als DataFrame)
    """
    station, daten = lade_standort(lat, lon)
    werte = jahreswerte(daten, hitze, regen)
    ergebnis = {
        "station": station,
        "schwellen": {"hitze_ab_c": hitze, "frost_unter_c": FROST_UNTER,
                      "starkregen_ab_mm": regen},
        **zusammenfassung(werte, referenz, aktuell),
    }
    return ergebnis, werte


if __name__ == "__main__":
    erg, _ = analysiere(sys.argv[1] if len(sys.argv) > 1 else "97070")
    print(json.dumps(erg, indent=2, ensure_ascii=False))
