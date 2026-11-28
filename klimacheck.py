"""
Klimarisiko-Check fuer den Standort  -  Hackathon "KI fuer nachhaltige Entwicklung"
Daten: Deutscher Wetterdienst (DWD), Open Data, Tageswerte KL

Start:  pip install streamlit pandas requests
        streamlit run klimacheck.py
"""

import io
import re
import zipfile
from math import radians, sin, cos, asin, sqrt

import pandas as pd
import requests
import streamlit as st

BASE = ("https://opendata.dwd.de/climate_environment/CDC/"
        "observations_germany/climate/daily/kl")
STATION_LIST = f"{BASE}/historical/KL_Tageswerte_Beschreibung_Stationen.txt"

# Orte zum Auswaehlen (Name -> lat, lon). Einfach erweitern.
ORTE = {
    "Würzburg":      (49.7913, 9.9534),
    "Schweinfurt":   (50.0498, 10.2336),
    "Kitzingen":     (49.7400, 10.1500),
    "Bad Kissingen": (50.1996, 10.0772),
    "Aschaffenburg": (49.9769, 9.1521),
    "Bamberg":       (49.8988, 10.9028),
    "Nürnberg":      (49.4521, 11.0767),
    "München":       (48.1374, 11.5755),
    "Frankfurt":     (50.1109, 8.6821),
}


# ----------------------------------------------------------------------
# Daten laden
# ----------------------------------------------------------------------
def haversine(lat1, lon1, lat2, lon2):
    """Entfernung in km zwischen zwei Koordinaten."""
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


@st.cache_data(ttl=3600, show_spinner=False)
def lade_stationen():
    """Stationsliste des DWD einlesen."""
    txt = requests.get(STATION_LIST, timeout=60).content.decode("latin-1")
    muster = re.compile(
        r"^(\d{5})\s+(\d{8})\s+(\d{8})\s+(-?\d+)\s+"
        r"(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(.+?)\s{2,}(.+?)\s*$"
    )
    zeilen = []
    for zeile in txt.splitlines()[2:]:
        t = muster.match(zeile)
        if t:
            zeilen.append({
                "id": t.group(1),
                "von": int(t.group(2)[:4]),
                "bis": int(t.group(3)[:4]),
                "hoehe": int(t.group(4)),
                "lat": float(t.group(5)),
                "lon": float(t.group(6)),
                "name": t.group(7).strip(),
                "land": t.group(8).strip(),
            })
    return pd.DataFrame(zeilen)


def naechste_station(stationen, lat, lon, start_jahr=1970, aktuell_ab=2024):
    """Naechstgelegene Station mit langer und aktueller Messreihe."""
    passend = stationen[(stationen["von"] <= start_jahr) & (stationen["bis"] >= aktuell_ab)].copy()
    if passend.empty:                      # Notfall: nur aktuelle Reihe verlangen
        passend = stationen[stationen["bis"] >= aktuell_ab].copy()
    passend["km"] = passend.apply(lambda r: haversine(lat, lon, r["lat"], r["lon"]), axis=1)
    return passend.sort_values("km").iloc[0]


def _lies_zip(url):
    """Produktdatei aus einem DWD-Zip als DataFrame."""
    roh = requests.get(url, timeout=120).content
    with zipfile.ZipFile(io.BytesIO(roh)) as z:
        name = [n for n in z.namelist() if n.startswith("produkt_")][0]
        with z.open(name) as f:
            return pd.read_csv(f, sep=";", skipinitialspace=True, na_values=[-999, "-999"])


@st.cache_data(ttl=3600, show_spinner=False)
def lade_messwerte(station_id):
    """Historische und aktuelle Tageswerte einer Station zusammenfuehren."""
    teile = []

    # historische Datei: Dateiname enthaelt den Zeitraum, daher Verzeichnis lesen
    index = requests.get(f"{BASE}/historical/", timeout=60).text
    treffer = re.search(rf"tageswerte_KL_{station_id}_\d+_\d+_hist\.zip", index)
    if treffer:
        teile.append(_lies_zip(f"{BASE}/historical/{treffer.group(0)}"))

    try:
        teile.append(_lies_zip(f"{BASE}/recent/tageswerte_KL_{station_id}_akt.zip"))
    except Exception:
        pass

    if not teile:
        raise RuntimeError("Keine Daten fuer diese Station gefunden.")

    df = pd.concat(teile, ignore_index=True)
    df["datum"] = pd.to_datetime(df["MESS_DATUM"], format="%Y%m%d")
    df = df.drop_duplicates(subset="datum", keep="last").sort_values("datum")
    df["jahr"] = df["datum"].dt.year
    return df[["datum", "jahr", "TXK", "TNK", "RSK"]]


# ----------------------------------------------------------------------
# Auswertung
# ----------------------------------------------------------------------
def kennzahlen(df, hitze=30.0, regen=20.0, min_tage=330):
    """Hitze-, Frost- und Starkregentage pro Jahr. Unvollstaendige Jahre fliegen raus."""
    g = df.groupby("jahr")
    out = pd.DataFrame({
        "Hitzetage":       g["TXK"].apply(lambda s: (s >= hitze).sum()),
        "Frosttage":       g["TNK"].apply(lambda s: (s < 0).sum()),
        "Starkregentage":  g["RSK"].apply(lambda s: (s >= regen).sum()),
        "tage_temp":       g["TXK"].count(),
        "tage_regen":      g["RSK"].count(),
    })
    out["vollstaendig"] = (out["tage_temp"] >= min_tage) & (out["tage_regen"] >= min_tage)
    return out


def vergleich(kz, frueher, spaeter):
    """Mittelwerte zweier Zeitraeume vergleichen."""
    gut = kz[kz["vollstaendig"]]
    a = gut.loc[(gut.index >= frueher[0]) & (gut.index <= frueher[1])]
    b = gut.loc[(gut.index >= spaeter[0]) & (gut.index <= spaeter[1])]
    spalten = ["Hitzetage", "Frosttage", "Starkregentage"]
    return pd.DataFrame({
        f"{frueher[0]}-{frueher[1]}": a[spalten].mean().round(1),
        f"{spaeter[0]}-{spaeter[1]}": b[spalten].mean().round(1),
        "Veränderung":                (b[spalten].mean() - a[spalten].mean()).round(1),
    }), len(a), len(b)


# ----------------------------------------------------------------------
# Massnahmen (einfache Regeln, kein Modell)
# ----------------------------------------------------------------------
MASSNAHMEN = {
    "Werkhalle": {
        "hitze": ["Verschattung und Nachtlüftung für die Halle prüfen",
                  "Hitzeplan: Pausen und schwere Arbeiten in die kühlen Stunden legen",
                  "Trinkwasserstellen und Ventilatoren an Arbeitsplätzen einrichten"],
        "regen": ["Dachrinnen und Abläufe vor der Starkregensaison kontrollieren",
                  "Elektrik und Lager nicht ebenerdig an gefährdeten Stellen halten"],
        "frost": ["Frostschutz für Leitungen und Tore in ungeheizten Bereichen"],
    },
    "Lager im Freien": {
        "hitze": ["Empfindliche Ware beschatten oder überdachen",
                  "Materialien auf Hitzebeständigkeit prüfen (Verzug, Austrocknung)"],
        "regen": ["Planen oder Überdachung für die Lagerfläche",
                  "Ware auf Paletten lagern, nicht direkt auf dem Boden",
                  "Entwässerung und Gefälle der Lagerfläche prüfen"],
        "frost": ["Frostempfindliche Ware vor Dezember einlagern oder abdecken"],
    },
    "Baustellen": {
        "hitze": ["Arbeitszeiten an Hitzetagen vorverlegen",
                  "Sonnenschutz, Pausenzelte und Trinkwasser fest einplanen"],
        "regen": ["Wetterwarnung in die Tagesplanung einbauen",
                  "Puffertage für Starkregen in die Terminplanung aufnehmen"],
        "frost": ["Frostschutz für Mörtel und Beton, Winterbauplan erstellen"],
    },
    "Fuhrpark": {
        "hitze": ["Fahrzeugklimatisierung und Reifendruck bei Hitze prüfen",
                  "Kühlkette bei Transporten im Sommer absichern"],
        "regen": ["Routen bei Starkregen umplanen, Fahrer informieren",
                  "Stellplätze auf Überflutungsgefahr prüfen"],
        "frost": ["Winterreifen und Batteriecheck früher im Jahr einplanen"],
    },
}


def empfehlungen(betrieb, verglich_df):
    """Drei Massnahmen auf Basis der groessten Veraenderungen."""
    v = verglich_df["Veränderung"]
    basis = verglich_df[verglich_df.columns[0]]        # frueherer Zeitraum
    katalog = MASSNAHMEN[betrieb]

    def relativ(name):
        """Veraenderung in Prozent des frueheren Mittelwerts."""
        b = basis.get(name, 0)
        return abs(v.get(name, 0)) / b * 100 if b else 0

    reihenfolge = []
    if v.get("Hitzetage", 0) > 0:
        reihenfolge.append(("hitze", relativ("Hitzetage")))
    if v.get("Starkregentage", 0) > 0:
        reihenfolge.append(("regen", relativ("Starkregentage")))
    if v.get("Frosttage", 0) < 0:
        reihenfolge.append(("frost", relativ("Frosttage")))
    reihenfolge.sort(key=lambda x: -x[1])

    liste = []
    for schluessel, _ in reihenfolge:
        for m in katalog[schluessel]:
            if m not in liste:
                liste.append(m)
    for rest in ("hitze", "regen", "frost"):          # auffuellen, falls zu wenig
        for m in katalog[rest]:
            if len(liste) >= 3:
                break
            if m not in liste:
                liste.append(m)
    return liste[:3]


# ----------------------------------------------------------------------
# Oberflaeche
# ----------------------------------------------------------------------
st.set_page_config(page_title="Klimarisiko-Check", page_icon="🌡️", layout="wide")
st.title("🌡️ Klimarisiko-Check für den Standort")
st.caption("Wie hat sich das Klima an Ihrem Standort verändert und was können Sie tun? "
           "Datenquelle: Deutscher Wetterdienst, Open Data.")

with st.sidebar:
    st.header("Eingaben")
    ort = st.selectbox("Standort", list(ORTE.keys()))
    betrieb = st.selectbox("Art des Betriebs", list(MASSNAHMEN.keys()))
    st.divider()
    st.caption("Schwellenwerte")
    hitze_grenze = st.slider("Hitzetag ab (°C)", 25.0, 35.0, 30.0, 0.5)
    regen_grenze = st.slider("Starkregentag ab (mm)", 10.0, 40.0, 20.0, 1.0)
    st.divider()
    frueher = st.slider("Vergleichszeitraum früher", 1950, 2000, (1961, 1990))
    spaeter = st.slider("Vergleichszeitraum heute", 1990, 2025, (1996, 2025))
    los = st.button("Auswerten", type="primary", use_container_width=True)

if los:
    lat, lon = ORTE[ort]
    try:
        with st.spinner("Stationsliste wird geladen ..."):
            stationen = lade_stationen()
        st_info = naechste_station(stationen, lat, lon)
        with st.spinner(f"Messwerte der Station {st_info['name']} werden geladen ..."):
            daten = lade_messwerte(st_info["id"])
    except Exception as fehler:
        st.error(f"Daten konnten nicht geladen werden: {fehler}")
        st.stop()

    st.success(
        f"Station **{st_info['name']}** (ID {st_info['id']}), "
        f"{st_info['km']:.0f} km von {ort} entfernt, "
        f"Messreihe {st_info['von']}–{st_info['bis']}."
    )

    kz = kennzahlen(daten, hitze_grenze, regen_grenze)
    tabelle, n_a, n_b = vergleich(kz, frueher, spaeter)

    if n_a == 0 or n_b == 0:
        st.warning("Für einen der Zeiträume liegen keine vollständigen Jahre vor. "
                   "Bitte die Zeiträume anpassen.")
        st.stop()

    st.subheader("Einschätzung")
    s1, s2, s3 = st.columns(3)
    for spalte, name, einheit in [(s1, "Hitzetage", "Tage/Jahr"),
                                  (s2, "Starkregentage", "Tage/Jahr"),
                                  (s3, "Frosttage", "Tage/Jahr")]:
        spalte.metric(
            name,
            f"{tabelle.loc[name, tabelle.columns[1]]:.1f} {einheit}",
            f"{tabelle.loc[name, 'Veränderung']:+.1f} gegenüber {frueher[0]}–{frueher[1]}",
        )

    st.dataframe(tabelle, use_container_width=True)
    st.caption(f"Mittelwerte aus {n_a} bzw. {n_b} vollständigen Messjahren.")

    st.subheader("Entwicklung über die Jahre")
    verlauf = kz[kz["vollstaendig"]][["Hitzetage", "Frosttage", "Starkregentage"]]
    st.line_chart(verlauf)
    st.caption("Zum Glätten: gleitender Mittelwert über 10 Jahre.")
    st.line_chart(verlauf.rolling(10, min_periods=5).mean())

    st.subheader(f"Drei Maßnahmen für: {betrieb}")
    massnahmen = empfehlungen(betrieb, tabelle)
    for i, m in enumerate(massnahmen, 1):
        st.markdown(f"**{i}.** {m}")

    # Bonus: Kurzbericht
    bericht = f"""# Klimarisiko-Check: {ort}

**Betrieb:** {betrieb}
**Wetterstation:** {st_info['name']} (ID {st_info['id']}), {st_info['km']:.0f} km entfernt
**Datenquelle:** Deutscher Wetterdienst, Tageswerte, Open Data

## Veränderung im Vergleich

{tabelle.to_markdown()}

Schwellenwerte: Hitzetag ab {hitze_grenze} °C (Tagesmaximum),
Starkregentag ab {regen_grenze} mm (Tagessumme), Frosttag unter 0 °C (Tagesminimum).

## Empfohlene Maßnahmen

1. {massnahmen[0]}
2. {massnahmen[1]}
3. {massnahmen[2]}

## Hinweis

Die Auswertung beruht auf gemessenen Wetterdaten der nächstgelegenen Station.
Sie ist keine Klimaprognose und ersetzt kein Hochwasser- oder Standortgutachten.
"""
    st.download_button("Kurzbericht herunterladen (für das Bankgespräch)",
                       bericht, file_name=f"klimarisiko_{ort.lower()}.md")
else:
    st.info("Links Standort und Betriebsart wählen, dann auf **Auswerten** klicken.")
