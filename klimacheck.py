"""
Klimarisiko-Check fuer den Standort  -  Hackathon "KI fuer nachhaltige Entwicklung"
Daten: Deutscher Wetterdienst (DWD), Open Data, Tageswerte KL

Start:  pip install streamlit pandas requests tabulate
        streamlit run klimacheck.py
"""

import io
import re
import zipfile
from math import radians, sin, cos, asin, sqrt

import altair as alt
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
    df["datum"] = pd.to_datetime(df["MESS_DATUM"].astype(str), format="%Y%m%d")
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
    out["vollstaendig"] = ((out["tage_temp"] >= min_tage) & (out["tage_regen"] >= min_tage)
                           & (out.index < pd.Timestamp.today().year))  # laufendes Jahr fehlt noch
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
# Jede Massnahme als Paar: (Deutsch, English)
MASSNAHMEN = {
    "Werkhalle": {
        "hitze": [("Verschattung und Nachtlüftung für die Halle prüfen",
                   "Check shading and night-time ventilation for the workshop"),
                  ("Hitzeplan: Pausen und schwere Arbeiten in die kühlen Stunden legen",
                   "Heat plan: schedule breaks and move heavy work to the cooler hours"),
                  ("Trinkwasserstellen und Ventilatoren an Arbeitsplätzen einrichten",
                   "Set up drinking water points and fans at workstations")],
        "regen": [("Dachrinnen und Abläufe vor der Starkregensaison kontrollieren",
                   "Inspect gutters and drains before the heavy rain season"),
                  ("Elektrik und Lager nicht ebenerdig an gefährdeten Stellen halten",
                   "Keep electrics and stock off the floor in exposed areas")],
        "frost": [("Frostschutz für Leitungen und Tore in ungeheizten Bereichen",
                   "Protect pipes and doors in unheated areas against frost")],
    },
    "Lager im Freien": {
        "hitze": [("Empfindliche Ware beschatten oder überdachen",
                   "Shade or roof over sensitive goods"),
                  ("Materialien auf Hitzebeständigkeit prüfen (Verzug, Austrocknung)",
                   "Check materials for heat resistance (warping, drying out)")],
        "regen": [("Planen oder Überdachung für die Lagerfläche",
                   "Add tarpaulins or a roof over the storage area"),
                  ("Ware auf Paletten lagern, nicht direkt auf dem Boden",
                   "Store goods on pallets, not directly on the ground"),
                  ("Entwässerung und Gefälle der Lagerfläche prüfen",
                   "Check the drainage and slope of the storage area")],
        "frost": [("Frostempfindliche Ware vor Dezember einlagern oder abdecken",
                   "Move frost-sensitive goods indoors or cover them before December")],
    },
    "Baustellen": {
        "hitze": [("Arbeitszeiten an Hitzetagen vorverlegen",
                   "Start work earlier on hot days"),
                  ("Sonnenschutz, Pausenzelte und Trinkwasser fest einplanen",
                   "Plan for sun protection, rest tents and drinking water")],
        "regen": [("Wetterwarnung in die Tagesplanung einbauen",
                   "Include weather warnings in daily planning"),
                  ("Puffertage für Starkregen in die Terminplanung aufnehmen",
                   "Add buffer days for heavy rain to the schedule")],
        "frost": [("Frostschutz für Mörtel und Beton, Winterbauplan erstellen",
                   "Protect mortar and concrete from frost and draw up a winter work plan")],
    },
    "Fuhrpark": {
        "hitze": [("Fahrzeugklimatisierung und Reifendruck bei Hitze prüfen",
                   "Check vehicle air conditioning and tyre pressure in hot weather"),
                  ("Kühlkette bei Transporten im Sommer absichern",
                   "Secure the cold chain for summer transport")],
        "regen": [("Routen bei Starkregen umplanen, Fahrer informieren",
                   "Reroute during heavy rain and inform drivers"),
                  ("Stellplätze auf Überflutungsgefahr prüfen",
                   "Check parking areas for flood risk")],
        "frost": [("Winterreifen und Batteriecheck früher im Jahr einplanen",
                   "Schedule winter tyres and battery checks earlier in the year")],
    },
}


GEFAHREN = {  # Schluessel: (Spalte, Symbol, Farbe)
    "hitze": ("Hitzetage", "☀️", "#e0621f"),
    "regen": ("Starkregentage", "🌧️", "#2f7fe0"),
    "frost": ("Frosttage", "❄️", "#7c64dc"),
}
GRAU = "#9a9a9a"


def stufe(frueher, spaeter):
    """Einfache Regel, kein Signifikanztest.
    Unter 1 Tag oder unter 10 % Unterschied gilt als 'kaum veraendert'."""
    diff = spaeter - frueher
    if abs(diff) < 1 or (frueher and abs(diff) / frueher < 0.10):
        return "gleich"
    if diff < 0:
        return "weniger"
    return "viel_mehr" if not frueher or diff / frueher >= 0.5 else "mehr"


def empfehlungen(betrieb, tabelle):
    """Eine Massnahme je Gefahr. Zuerst, was zugenommen hat (relativ),
    danach der Rest nach heutiger Haeufigkeit."""
    def rang(g):
        a, b = tabelle.loc[GEFAHREN[g][0]].iloc[:2]
        if stufe(a, b) in ("mehr", "viel_mehr"):
            return (1, (b - a) / a if a else float("inf"))
        return (0, b)
    reihenfolge = sorted(GEFAHREN, key=rang, reverse=True)
    return [(g, MASSNAHMEN[betrieb][g][0]) for g in reihenfolge]


# ----------------------------------------------------------------------
# Texte (Deutsch / English)
# ----------------------------------------------------------------------
TEXTE = {
    "Deutsch": {
        "titel": "Klimarisiko-Check",
        "untertitel": "Wie hat sich das Wetter an Ihrem Standort verändert und was können Sie tun?",
        "standort": "📍 Ihr Standort",
        "betrieb": "🏭 Ihr Betrieb",
        "einstellungen": "Einstellungen",
        "hitze_ab": "Hitzetag ab (°C)",
        "regen_ab": "Starkregentag ab (mm)",
        "frueher": "Zeitraum früher",
        "spaeter": "Zeitraum zuletzt",
        "laden": "Wetterdaten werden geladen ...",
        "fehler": "Daten konnten nicht geladen werden: {fehler}",
        "keine_jahre": "Für einen der Zeiträume liegen keine vollständigen Jahre vor. "
                       "Bitte die Zeiträume anpassen.",
        "fazit_mehr": "{symbol} **{name}** haben am stärksten zugenommen: "
                      "von {a} auf {b} pro Jahr.",
        "fazit_ruhig": "Keiner der drei Werte hat deutlich zugenommen.",
        "quelle": "Gemessenes Wetter der Station {station}, {km:.0f} km entfernt "
                  "(Deutscher Wetterdienst). Keine Prognose.",
        "namen": {"Hitzetage": "Hitzetage", "Frosttage": "Frosttage",
                  "Starkregentage": "Starkregentage", "Veränderung": "Veränderung"},
        "regel": {"hitze": "Tage ab {hitze} °C", "regen": "Tage ab {regen} mm Regen",
                  "frost": "Tage unter 0 °C"},
        "stufen": {"viel_mehr": "Viel mehr", "mehr": "Mehr", "gleich": "Kaum verändert",
                   "weniger": "Weniger"},
        "pro_jahr": "Durchschnitt: Tage pro Jahr",
        "tun": "Das können Sie tun",
        "wichtig": "Priorität {nr}",
        "warum": "{name}: {a} → {b} pro Jahr",
        "verlauf": "Jahr für Jahr",
        "verlauf_hilfe": "Ein Balken = ein Jahr. Grau: {frueher}. Farbig: {spaeter}. "
                         "Linien: Durchschnitt.",
        "jahr": "Jahr",
        "tage": "Tage",
        "download": "📄 Kurzbericht für das Bankgespräch",
        "details": "Zahlen und Methode",
        "methode": "Station {station} (ID {id}), Messreihe {von}–{bis}. Mittelwerte aus "
                   "{n_a} bzw. {n_b} vollständigen Jahren. „Kaum verändert“: Unterschied unter "
                   "1 Tag oder unter 10 % (einfache Regel, kein statistischer Test).",
        "datei": "klimarisiko",
        "orte": {},
        "betriebe": {},
        "bericht": """# Klimarisiko-Check: {ort}

**Betrieb:** {betrieb}
**Wetterstation:** {station} (ID {id}), {km:.0f} km entfernt
**Datenquelle:** Deutscher Wetterdienst, Tageswerte, Open Data

## Veränderung im Vergleich (Tage pro Jahr)

{tabelle}

Schwellenwerte: Hitzetag ab {hitze} °C (Tagesmaximum),
Starkregentag ab {regen} mm (Tagessumme), Frosttag unter 0 °C (Tagesminimum).

## Empfohlene Maßnahmen

{liste}

## Hinweis

Die Auswertung beruht auf gemessenen Wetterdaten der nächstgelegenen Station.
Sie ist keine Klimaprognose und ersetzt kein Hochwasser- oder Standortgutachten.
""",
    },
    "English": {
        "titel": "Climate Risk Check",
        "untertitel": "How has the weather at your location changed, and what can you do?",
        "standort": "📍 Your location",
        "betrieb": "🏭 Your business",
        "einstellungen": "Settings",
        "hitze_ab": "Hot day from (°C)",
        "regen_ab": "Heavy rain day from (mm)",
        "frueher": "Earlier period",
        "spaeter": "Recent period",
        "laden": "Loading weather data ...",
        "fehler": "Could not load the data: {fehler}",
        "keine_jahre": "One of the periods has no complete years. Please adjust the periods.",
        "fazit_mehr": "{symbol} **{name}** went up the most: from {a} to {b} a year.",
        "fazit_ruhig": "None of the three measures went up clearly.",
        "quelle": "Measured weather at station {station}, {km:.0f} km away "
                  "(German Weather Service). Not a forecast.",
        "namen": {"Hitzetage": "Hot days", "Frosttage": "Frost days",
                  "Starkregentage": "Heavy rain days", "Veränderung": "Change"},
        "regel": {"hitze": "Days of {hitze} °C or more", "regen": "Days with {regen} mm of rain or more",
                  "frost": "Days below 0 °C"},
        "stufen": {"viel_mehr": "Much more", "mehr": "More", "gleich": "Little change",
                   "weniger": "Fewer"},
        "pro_jahr": "Average days per year",
        "tun": "What you can do",
        "wichtig": "Priority {nr}",
        "warum": "{name}: {a} → {b} a year",
        "verlauf": "Year by year",
        "verlauf_hilfe": "One bar = one year. Grey: {frueher}. Colour: {spaeter}. Lines: average.",
        "jahr": "Year",
        "tage": "Days",
        "download": "📄 Short report for your bank meeting",
        "details": "Numbers and method",
        "methode": "Station {station} (ID {id}), records {von}–{bis}. Averages from {n_a} and "
                   "{n_b} complete years. “Little change”: a difference under 1 day or under "
                   "10% (a simple rule, not a statistical test).",
        "datei": "climate_risk",
        "orte": {"Nürnberg": "Nuremberg", "München": "Munich"},
        "betriebe": {"Werkhalle": "Workshop", "Lager im Freien": "Outdoor storage",
                     "Baustellen": "Construction sites", "Fuhrpark": "Vehicle fleet"},
        "bericht": """# Climate Risk Check: {ort}

**Business:** {betrieb}
**Weather station:** {station} (ID {id}), {km:.0f} km away
**Data source:** German Weather Service (DWD), daily values, Open Data

## Change between the periods (days per year)

{tabelle}

Thresholds: hot day from {hitze} °C (daily maximum),
heavy rain day from {regen} mm (daily total), frost day below 0 °C (daily minimum).

## Recommended actions

{liste}

## Note

This analysis is based on measured weather data from a nearby station.
It is not a climate forecast and does not replace a flood or site survey.
""",
    },
}


# ----------------------------------------------------------------------
# Diagramme
# ----------------------------------------------------------------------
def vergleich_diagramm(a, b, label_a, label_b, farbe, text_a, text_b):
    """Zwei Saeulen: frueher (grau) gegen zuletzt (farbig), Werte direkt beschriftet."""
    df = pd.DataFrame({"zeit": [label_a, label_b], "wert": [a, b], "text": [text_a, text_b]})
    basis = alt.Chart(df).encode(
        x=alt.X("zeit:N", sort=None, title=None,
                axis=alt.Axis(labelAngle=0, ticks=False, labelFontSize=13)),
        y=alt.Y("wert:Q", axis=None,
                scale=alt.Scale(domain=[0, max(a, b, 1) * 1.25])),
    )
    saeulen = basis.mark_bar(size=56, cornerRadiusEnd=4).encode(
        color=alt.Color("zeit:N", legend=None,
                        scale=alt.Scale(domain=[label_a, label_b], range=[GRAU, farbe])),
        tooltip=[alt.Tooltip("zeit:N", title=" "), alt.Tooltip("text:N", title=" ")],
    )
    werte = basis.mark_text(dy=-12, fontSize=24, fontWeight="bold", color="#191919").encode(
        text="text:N")
    return (saeulen + werte).properties(height=190)


def verlauf_diagramm(kz, spalte, frueher, spaeter, farbe, titel_jahr, titel_tage):
    """Ein Balken je vollstaendigem Jahr, Durchschnittslinie je Zeitraum."""
    df = kz[kz["vollstaendig"]].reset_index()[["jahr", spalte]].rename(columns={spalte: "wert"})
    df["links"], df["rechts"] = df["jahr"] - 0.4, df["jahr"] + 0.4
    df["farbe"], df["null"] = "#d9d9d9", 0
    df.loc[df["jahr"].between(*frueher), "farbe"] = GRAU
    df.loc[df["jahr"].between(*spaeter), "farbe"] = farbe
    x_skala = alt.Scale(domain=[int(df["jahr"].min()) - 1, int(df["jahr"].max()) + 1], nice=False)
    balken = alt.Chart(df).mark_bar().encode(
        x=alt.X("links:Q", scale=x_skala, title=None, axis=alt.Axis(format="d", grid=False)),
        x2="rechts",
        y=alt.Y("wert:Q", title=titel_tage),
        y2="null",
        color=alt.Color("farbe:N", scale=None),
        tooltip=[alt.Tooltip("jahr:Q", title=titel_jahr, format="d"),
                 alt.Tooltip("wert:Q", title=titel_tage)],
    )
    mittel = pd.DataFrame([
        {"von": z[0] - 0.4, "bis": z[1] + 0.4,
         "wert": df.loc[df["jahr"].between(*z), "wert"].mean()}
        for z in (frueher, spaeter)])
    linien = alt.Chart(mittel).mark_rule(strokeWidth=3, color="#191919").encode(
        x=alt.X("von:Q", scale=x_skala), x2="bis", y="wert:Q")
    return (balken + linien).properties(height=300)


# ----------------------------------------------------------------------
# Oberflaeche
# ----------------------------------------------------------------------
st.set_page_config(page_title="Klimarisiko-Check", page_icon="🌡️", layout="wide",
                   initial_sidebar_state="collapsed")

kopf, wahl = st.columns([4, 1], vertical_alignment="bottom")
with wahl:
    sprache = st.radio("Sprache / Language", list(TEXTE), horizontal=True, key="sprache")
T = TEXTE[sprache]
SPRACH_INDEX = list(TEXTE).index(sprache)           # 0 = Deutsch, 1 = English
with kopf:
    st.title("🌡️ " + T["titel"])


def auswahl(widget, name, label, optionen, **kwargs):
    """Je Sprache ein eigenes Widget, damit der Browser die Beschriftungen neu zeichnet.
    Die Auswahl selbst bleibt beim Sprachwechsel erhalten."""
    key = f"{name}_{sprache}"
    if key not in st.session_state:
        st.session_state[key] = st.session_state.get(name, optionen[0])
    st.session_state[name] = widget(label, optionen, key=key, **kwargs)
    return st.session_state[name]

st.markdown(T["untertitel"])

e1, e2 = st.columns(2)
ort = auswahl(e1.selectbox, "ort", T["standort"], list(ORTE),
              format_func=lambda o: T["orte"].get(o, o))
betrieb = auswahl(e2.selectbox, "betrieb", T["betrieb"], list(MASSNAHMEN),
                  format_func=lambda b: T["betriebe"].get(b, b))

with st.sidebar:
    st.header(T["einstellungen"])
    hitze_grenze = st.slider(T["hitze_ab"], 25.0, 35.0, 30.0, 0.5, key="hitze")
    regen_grenze = st.slider(T["regen_ab"], 10.0, 40.0, 20.0, 1.0, key="regen")
    frueher = st.slider(T["frueher"], 1950, 2000, (1961, 1990), key="frueher")
    spaeter = st.slider(T["spaeter"], 1990, 2025, (1996, 2025), key="spaeter")

lat, lon = ORTE[ort]
ort_name = T["orte"].get(ort, ort)
betrieb_name = T["betriebe"].get(betrieb, betrieb)
try:
    with st.spinner(T["laden"]):
        st_info = naechste_station(lade_stationen(), lat, lon)
        daten = lade_messwerte(st_info["id"])
except Exception as fehler:
    st.error(T["fehler"].format(fehler=fehler))
    st.stop()

kz = kennzahlen(daten, hitze_grenze, regen_grenze)
tabelle, n_a, n_b = vergleich(kz, frueher, spaeter)
if n_a == 0 or n_b == 0:
    st.warning(T["keine_jahre"])
    st.stop()

label_a, label_b = f"{frueher[0]}–{frueher[1]}", f"{spaeter[0]}–{spaeter[1]}"


def zahlen(a, b):
    """Ganze Tage. Liegen beide Werte weniger als 1 Tag auseinander, eine Nachkommastelle,
    damit die Rundung keinen Unterschied vortaeuscht."""
    stellen = 1 if abs(b - a) < 1 else 0
    texte = [f"{w:.{stellen}f}" for w in (a, b)]
    if sprache == "Deutsch":
        texte = [t.replace(".", ",") for t in texte]
    return texte


def werte(g):
    return tabelle.loc[GEFAHREN[g][0]].iloc[:2]


massnahmen = empfehlungen(betrieb, tabelle)

# 1) Das Wichtigste in einem Satz
top = massnahmen[0][0]
a, b = werte(top)
if stufe(a, b) in ("mehr", "viel_mehr"):
    st.info("#### " + T["fazit_mehr"].format(
        symbol=GEFAHREN[top][1], name=T["namen"][GEFAHREN[top][0]], a=zahlen(a, b)[0], b=zahlen(a, b)[1]))
else:
    st.info("#### " + T["fazit_ruhig"])
st.caption(T["quelle"].format(station=st_info["name"], km=st_info["km"]))

# 2) Drei Karten
STIL = {"viel_mehr": ("red", ":material/keyboard_double_arrow_up:"),
        "mehr": ("orange", ":material/arrow_upward:"),
        "gleich": ("gray", ":material/arrow_forward:"),
        "weniger": ("blue", ":material/arrow_downward:")}
st.caption(T["pro_jahr"])
for karte, (g, (spalte, symbol, farbe)) in zip(st.columns(3), GEFAHREN.items()):
    a, b = werte(g)
    s_ = stufe(a, b)
    with karte.container(border=True):
        st.subheader(f"{symbol} {T['namen'][spalte]}")
        st.badge(T["stufen"][s_], color=STIL[s_][0], icon=STIL[s_][1])
        st.altair_chart(vergleich_diagramm(a, b, label_a, label_b, farbe, *zahlen(a, b)),
                        width="stretch")
        st.caption(T["regel"][g].format(hitze=f"{hitze_grenze:g}", regen=f"{regen_grenze:g}"))

# 3) Massnahmen
st.header("✅ " + T["tun"])
for nr, (karte, (g, paar)) in enumerate(zip(st.columns(3), massnahmen), 1):
    spalte, symbol, _ = GEFAHREN[g]
    a, b = werte(g)
    with karte.container(border=True, height="stretch"):
        st.caption(T["wichtig"].format(nr=nr))
        st.markdown(f"#### {symbol} {paar[SPRACH_INDEX]}")
        st.caption(T["warum"].format(name=T["namen"][spalte], a=zahlen(a, b)[0], b=zahlen(a, b)[1]))

# 4) Verlauf
st.header("📊 " + T["verlauf"])
gewaehlt = auswahl(
    st.radio, "verlauf", T["verlauf"], list(GEFAHREN), horizontal=True,
    label_visibility="collapsed",
    format_func=lambda g: f"{GEFAHREN[g][1]} {T['namen'][GEFAHREN[g][0]]}")
st.altair_chart(verlauf_diagramm(kz, GEFAHREN[gewaehlt][0], frueher, spaeter,
                                 GEFAHREN[gewaehlt][2], T["jahr"], T["tage"]), width="stretch")
st.caption(T["verlauf_hilfe"].format(frueher=label_a, spaeter=label_b))

# 5) Bericht und Details
anzeige = tabelle.rename(index=T["namen"], columns=T["namen"])
bericht = T["bericht"].format(
    ort=ort_name, betrieb=betrieb_name, station=st_info["name"], id=st_info["id"],
    km=st_info["km"], tabelle=anzeige.to_markdown(), hitze=hitze_grenze, regen=regen_grenze,
    liste="\n".join(f"{i}. {paar[SPRACH_INDEX]}" for i, (_, paar) in enumerate(massnahmen, 1)))
st.download_button(T["download"], bericht, type="primary",
                   file_name=f"{T['datei']}_{ort_name.lower()}.md")

with st.expander(T["details"]):
    st.dataframe(anzeige, width="stretch")
    st.caption(T["methode"].format(
        station=st_info["name"], id=st_info["id"], von=st_info["von"], bis=st_info["bis"],
        n_a=n_a, n_b=n_b))
