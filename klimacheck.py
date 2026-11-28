"""
Klimarisiko-Check fuer den Standort  -  Hackathon "KI fuer nachhaltige Entwicklung"
Daten: Deutscher Wetterdienst (DWD), Open Data, Tageswerte KL

Start:  pip install -U streamlit pandas requests tabulate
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

import firma as fm
import handlungsplan as hp
import stimme as sp

BASE = ("https://opendata.dwd.de/climate_environment/CDC/"
        "observations_germany/climate/daily/kl")
STATION_LIST = f"{BASE}/historical/KL_Tageswerte_Beschreibung_Stationen.txt"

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
    "Büro und Kundenräume": {
        "hitze": [("Sonnenschutz an Fenstern und Lüften in den kühlen Stunden",
                   "Shade the windows and air the rooms during the cooler hours")],
        "regen": [("Rückstauschutz und Abläufe an Eingang und Keller prüfen",
                   "Check backflow protection and drains at the entrance and basement")],
        "frost": [("Wege und Eingang früh räumen, Leitungen vor Frost schützen",
                   "Clear paths and entrances early and protect pipes from frost")],
    },
    "Landwirtschaft und Außenarbeit": {
        "hitze": [("Arbeit in die kühlen Stunden legen, Wasser und Schatten sichern",
                   "Work in the cooler hours and secure water and shade")],
        "regen": [("Entwässerung prüfen und Boden vor Abschwemmung schützen",
                   "Check drainage and protect soil from being washed away")],
        "frost": [("Frostschutz für empfindliche Kulturen und Wasserleitungen planen",
                   "Plan frost protection for sensitive crops and water pipes")],
    },
}

# Wessen Massnahme zaehlt zuerst, wenn ein Betrieb mehrere Bereiche hat
VORRANG = {
    "hitze": ["Baustellen", "Landwirtschaft und Außenarbeit", "Werkhalle",
              "Büro und Kundenräume", "Lager im Freien", "Fuhrpark"],
    "regen": ["Lager im Freien", "Baustellen", "Landwirtschaft und Außenarbeit",
              "Fuhrpark", "Werkhalle", "Büro und Kundenräume"],
    "frost": ["Baustellen", "Landwirtschaft und Außenarbeit", "Lager im Freien",
              "Fuhrpark", "Werkhalle", "Büro und Kundenräume"],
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


def empfehlungen(bereiche, tabelle):
    """Eine Massnahme je Gefahr. Zuerst, was zugenommen hat (relativ),
    danach der Rest nach heutiger Haeufigkeit."""
    def rang(g):
        a, b = tabelle.loc[GEFAHREN[g][0]].iloc[:2]
        if stufe(a, b) in ("mehr", "viel_mehr"):
            return (1, (b - a) / a if a else float("inf"))
        return (0, b)
    reihenfolge = sorted(GEFAHREN, key=rang, reverse=True)
    return [(g, MASSNAHMEN[next(x for x in VORRANG[g] if x in bereiche)][g][0])
            for g in reihenfolge]


# ----------------------------------------------------------------------
# Texte (Deutsch / English)
# ----------------------------------------------------------------------
TEXTE = {
    "Deutsch": {
        "titel": "Klimarisiko-Check",
        "untertitel": "Wie hat sich das Wetter an Ihrem Standort verändert und was können Sie tun?",
        "s_firma": "1 · Ihr Unternehmen",
        "suche": "Firmenname und Ort, oder Adresse",
        "suche_beispiel": "z. B. SEHO Systems Kreuzwertheim",
        "datenschutz": "Die Suche läuft über OpenStreetMap.",
        "nichts": "Nichts gefunden. Geben Sie Straße, Hausnummer und Ort ein.",
        "suchfehler": "Die Suche ist gerade nicht erreichbar: {fehler}",
        "aendern": "Andere Firma",
        "name": "Firmenname",
        "punkte": "Orange: Ihr Standort. Blau: Wetterstation.",
        "korrigieren": "Standort ungenau?",
        "koordinaten": "Koordinaten einfügen (Breite, Länge), z. B. aus einer Karten-App",
        "koordinaten_fehler": "Bitte so eingeben: 49.7905, 9.5264",
        "s_betrieb": "2 · Was macht Ihr Betrieb?",
        "website": "Website (optional)",
        "lesen": "Website auswerten",
        "verstehen": "Betrieb wird erkannt ...",
        "beschreibung": "Tätigkeit und Geschäftsmodell (frei änderbar)",
        "beschreibung_beispiel": "z. B. Wir bauen Holzfenster, lagern Holz draußen und "
                                 "montieren beim Kunden.",
        "quelle_ki": "✨ Von der KI zusammengefasst. Bitte prüfen und anpassen.",
        "quelle_web": "Von der Website übernommen. Bitte prüfen und anpassen.",
        "quelle_leer": "Keine Angaben gefunden. Bitte kurz selbst beschreiben.",
        "quelle_leer_web": "Die Website konnte nicht ausgewertet werden. Ihr Text bleibt.",
        "bereiche": "Wetterempfindliche Bereiche",
        "bereiche_fehlen": "Beschreiben Sie Ihren Betrieb oder wählen Sie mindestens einen Bereich.",
        "auswahl": "Bitte wählen",
        "ki_knopf": "✨ Mit KI auf meinen Betrieb zuschneiden",
        "ki_laeuft": "Die KI schreibt Ihre Maßnahmen ...",
        "ki_fehler": "Die KI hat nicht geantwortet. Es gelten die Standard-Maßnahmen.",
        "ki_hinweis": "✨ KI-Vorschläge zu Ihrer Beschreibung. Bitte fachlich prüfen.",
        "wenig_jahre": "Hinweis: Vergleich beruht nur auf {n_a} bzw. {n_b} vollständigen Jahren.",
        "sprechen": "🎙️ Oder einfach erzählen, was Ihr Betrieb macht",
        "zuhoeren": "Ihre Aufnahme wird verstanden ...",
        "nichts_verstanden": "Nichts verstanden. Bitte noch einmal aufnehmen.",
        "stimme_fehler": "Die Spracherkennung hat nicht geklappt. Bitte tippen Sie den Text.",
        "stimme_online": "Die Aufnahme wird zur Erkennung an ElevenLabs gesendet.",
        "quelle_stimme": "🎙️ Aus Ihrer Aufnahme. Bitte prüfen und anpassen.",
        "assistent": "Erklären lassen",
        "assistent_hinweis": "Der Assistent erklärt Ergebnis und Maßnahmen und übt mit Ihnen das "
                             "Bankgespräch. Beim Start gehen Ihre Stimme und diese Auswertung "
                             "an ElevenLabs.",
        "assistent_fehlt": "Sprachassistent noch nicht eingerichtet "
                           "(Anleitung: docs/elevenlabs-agent.md).",
        "bank": "Das sagen Sie der Bank",
        "bank_pruefung": "Wir haben die gemessenen Wetterdaten für unseren Standort geprüft: "
                         "DWD-Station {station}, {km:.0f} km entfernt.",
        "bank_zahl": "{name} pro Jahr: {a} ({frueher}), {b} ({spaeter}).",
        "bank_massnahmen": "Diese Maßnahmen wurden uns vorgeschlagen: {liste}.",
        "bank_grenze": "Das sind Messwerte der Vergangenheit, keine Prognose und kein Gutachten.",
        "begruessung": "Hallo! Ich habe den Klimarisiko-Check für {firma} vor mir. Soll ich "
                       "erklären, was sich verändert hat?",
        "gespraech": {"start": "🎙️ Gespräch starten", "ende": "⏹️ Gespräch beenden",
                      "verbinde": "Verbinde ...", "spricht": "Der Assistent spricht",
                      "hoert": "Ich höre zu", "beendet": "Gespräch beendet",
                      "mikrofon": "Bitte erlauben Sie das Mikrofon im Browser.",
                      "fehler": "Fehler:"},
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
        "stufe_titel": {"selbst": "🛠️ Selbst erledigen", "bank": "🏦 Investieren",
                        "absichern": "🛡️ Absichern"},
        "stufe_hilfe": {"selbst": "Wenig Geld, ab morgen möglich",
                        "bank": "Mit Bank oder Förderprogramm",
                        "absichern": "Versicherung, Verträge, Notfallplan"},
        "kosten": "Kosten",
        "weitere": "Weitere Maßnahmen ({n})",
        "vorher": "Förderkredite und Zuschüsse immer vor Projektbeginn beantragen. "
                  "Konditionen bei der Hausbank oder Förderstelle prüfen.",
        "spaetfrost": "Für Wein und Obst zählen vor allem Frostnächte nach dem Austrieb "
                      "im April und Mai. Die Zahl der Frosttage im Jahr zeigt das nur grob.",
        "bank_invest": "Geplante Investitionen: {liste}.",
        "bank_schutz": "Absicherung: {liste}.",
        "bank_abschnitt": "Maßnahmen für das Bankgespräch",
        "checkliste": """## Fragen, die die Bank stellen wird

- [ ] Elementarschadenversicherung für Gebäude und Inhalt vorhanden?
- [ ] Liegt der Standort in einem Überschwemmungs- oder Starkregengebiet?
  (Hinweiskarte des LfU, Gefährdungsklasse beim Versicherer erfragen)
- [ ] Gibt es hitzeempfindliche Maschinen, Waren oder Arbeitsplätze?
- [ ] Welche Maßnahmen sind umgesetzt, welche geplant (Kosten, Zeitplan)?
""",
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
        "betriebe": {},
        "bericht": """# Klimarisiko-Check: {firma}

**Standort:** {adresse}
**Tätigkeit:** {beschreibung}
**Bereiche:** {betrieb}
**Wetterstation:** {station} (ID {id}), {km:.0f} km entfernt
**Datenquelle:** Deutscher Wetterdienst, Tageswerte, Open Data

## Veränderung im Vergleich (Tage pro Jahr)

{tabelle}

Schwellenwerte: Hitzetag ab {hitze} °C (Tagesmaximum),
Starkregentag ab {regen} mm (Tagessumme), Frosttag unter 0 °C (Tagesminimum).

## Maßnahmen für das Bankgespräch

{liste}

## Hinweis

Die Auswertung beruht auf gemessenen Wetterdaten der nächstgelegenen Station.
Sie ist keine Klimaprognose und ersetzt kein Hochwasser- oder Standortgutachten.
""",
    },
    "English": {
        "titel": "Climate Risk Check",
        "untertitel": "How has the weather at your location changed, and what can you do?",
        "s_firma": "1 · Your company",
        "suche": "Company name and town, or address",
        "suche_beispiel": "e.g. SEHO Systems Kreuzwertheim",
        "datenschutz": "Search uses OpenStreetMap.",
        "nichts": "Nothing found. Enter street, house number and town.",
        "suchfehler": "Search is not reachable right now: {fehler}",
        "aendern": "Other company",
        "name": "Company name",
        "punkte": "Orange: your location. Blue: weather station.",
        "korrigieren": "Location not exact?",
        "koordinaten": "Paste coordinates (latitude, longitude), e.g. from a map app",
        "koordinaten_fehler": "Please use this format: 49.7905, 9.5264",
        "s_betrieb": "2 · What does your business do?",
        "website": "Website (optional)",
        "lesen": "Read website",
        "verstehen": "Looking up your business ...",
        "beschreibung": "Activity and business model (edit freely)",
        "beschreibung_beispiel": "e.g. We build wooden windows, store timber outside and "
                                 "install at customers' sites.",
        "quelle_ki": "✨ Summarised by AI. Please check and adjust.",
        "quelle_web": "Taken from the website. Please check and adjust.",
        "quelle_leer": "No details found. Please describe it briefly yourself.",
        "quelle_leer_web": "The website could not be read. Your text is unchanged.",
        "bereiche": "Weather-sensitive areas",
        "bereiche_fehlen": "Describe your business or pick at least one area.",
        "auswahl": "Please choose",
        "ki_knopf": "✨ Tailor to my business with AI",
        "ki_laeuft": "The AI is writing your actions ...",
        "ki_fehler": "The AI did not answer. The standard actions apply.",
        "ki_hinweis": "✨ AI suggestions based on your description. Please have them checked.",
        "wenig_jahre": "Note: this comparison uses only {n_a} and {n_b} complete years.",
        "sprechen": "🎙️ Or just tell us what your business does",
        "zuhoeren": "Understanding your recording ...",
        "nichts_verstanden": "Nothing understood. Please record again.",
        "stimme_fehler": "Speech recognition did not work. Please type the text.",
        "stimme_online": "The recording is sent to ElevenLabs for recognition.",
        "quelle_stimme": "🎙️ From your recording. Please check and adjust.",
        "assistent": "Have it explained",
        "assistent_hinweis": "The assistant explains the result and actions and practises the bank "
                             "meeting with you. When you start, your voice and this analysis go "
                             "to ElevenLabs.",
        "assistent_fehlt": "Voice assistant not set up yet (guide: docs/elevenlabs-agent.md).",
        "bank": "What to tell your bank",
        "bank_pruefung": "We checked the measured weather data for our location: DWD station "
                         "{station}, {km:.0f} km away.",
        "bank_zahl": "{name} a year: {a} ({frueher}), {b} ({spaeter}).",
        "bank_massnahmen": "These actions were suggested to us: {liste}.",
        "bank_grenze": "These are past measurements, not a forecast or an expert report.",
        "begruessung": "Hello! I have the climate risk check for {firma} in front of me. Shall I "
                       "explain what has changed?",
        "gespraech": {"start": "🎙️ Start conversation", "ende": "⏹️ End conversation",
                      "verbinde": "Connecting ...", "spricht": "The assistant is speaking",
                      "hoert": "I am listening", "beendet": "Conversation ended",
                      "mikrofon": "Please allow the microphone in your browser.",
                      "fehler": "Error:"},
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
        "stufe_titel": {"selbst": "🛠️ Do it yourself", "bank": "🏦 Invest",
                        "absichern": "🛡️ Protect"},
        "stufe_hilfe": {"selbst": "Little money, can start tomorrow",
                        "bank": "With your bank or a funding programme",
                        "absichern": "Insurance, contracts, emergency plan"},
        "kosten": "Cost",
        "weitere": "More actions ({n})",
        "vorher": "Always apply for subsidised loans and grants before the project starts. "
                  "Check the terms with your bank or the funding body.",
        "spaetfrost": "For wine and fruit, what matters most is frost after budburst in "
                      "April and May. The yearly frost-day count shows this only roughly.",
        "bank_invest": "Planned investments: {liste}.",
        "bank_schutz": "Protection: {liste}.",
        "bank_abschnitt": "Actions for the bank meeting",
        "checkliste": """## Questions your bank will ask

- [ ] Do you have natural hazard insurance for building and contents?
- [ ] Is the site in a flood or heavy rain risk area?
  (LfU hazard map; ask your insurer for the hazard class)
- [ ] Are there heat-sensitive machines, goods or workplaces?
- [ ] Which measures are done, which are planned (cost, timeline)?
""",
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
        "betriebe": {"Werkhalle": "Workshop", "Lager im Freien": "Outdoor storage",
                     "Baustellen": "Construction sites", "Fuhrpark": "Vehicle fleet",
                     "Büro und Kundenräume": "Office and customer rooms",
                     "Landwirtschaft und Außenarbeit": "Farming and outdoor work"},
        "bericht": """# Climate Risk Check: {firma}

**Location:** {adresse}
**Activity:** {beschreibung}
**Areas:** {betrieb}
**Weather station:** {station} (ID {id}), {km:.0f} km away
**Data source:** German Weather Service (DWD), daily values, Open Data

## Change between the periods (days per year)

{tabelle}

Thresholds: hot day from {hitze} °C (daily maximum),
heavy rain day from {regen} mm (daily total), frost day below 0 °C (daily minimum).

## Actions for the bank meeting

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
KI_SPRACHE = "Deutsch" if sprache == "Deutsch" else "Englisch"   # Sprache der KI-Antwort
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


def feld(widget, ablage, name, label, **kwargs):
    """Eingabefeld, dessen Wert beim Sprachwechsel erhalten bleibt (liegt in `ablage`)."""
    key = f"{name}_{ablage.get('uid', 0)}_{sprache}"
    if key not in st.session_state:
        st.session_state[key] = ablage.get(name, "")
    ablage[name] = widget(label, key=key, **kwargs)
    return ablage[name]


def neue_uid():
    st.session_state["zaehler"] = st.session_state.get("zaehler", 0) + 1
    return st.session_state["zaehler"]


def waehle(treffer):
    st.session_state["firma"] = {
        **treffer, "uid": neue_uid(), "neu": True,
        "firmenname": treffer["name"] if treffer["ist_firma"] else ""}


def andere_firma():
    st.session_state.pop("firma", None)


def verstehe(f):
    """Website suchen, lesen und den Betrieb zusammenfassen."""
    meta, text = "", ""
    try:
        f["website"] = f.get("website") or fm.website_zu(f["osm"])
    except Exception:
        f.setdefault("website", "")
    if f["website"]:
        try:
            meta, text = fm.website_lesen(f["website"])
        except Exception:
            pass
    beschreibung, bereiche, quelle = "", [], "quelle_leer"
    modell = fm.ki_modell()
    if modell and (text or meta):
        try:
            beschreibung, bereiche = fm.ki_profil(
                modell, f["firmenname"], f["adresse"], f["art"], meta + " " + text,
                KI_SPRACHE)
            quelle = "quelle_ki"
        except Exception:
            pass
    if not beschreibung and meta:
        beschreibung, quelle = meta, "quelle_web"
    if not beschreibung and f.get("beschreibung"):
        beschreibung, quelle = f["beschreibung"], "quelle_leer_web"
    bereiche = bereiche or fm.bereiche_erkennen(f"{f['firmenname']} {f['art']} {beschreibung}")
    f.update(beschreibung=beschreibung, bereiche=bereiche, quelle=quelle,
             erkannt_fuer=beschreibung, neu=False)


# Schritt 1: Firma suchen
st.subheader(T["s_firma"])
if "firma" not in st.session_state:
    frage = feld(st.text_input, st.session_state.setdefault("suchfeld", {}), "text", T["suche"],
                 placeholder=T["suche_beispiel"], live="500ms")
    st.caption(T["datenschutz"])
    if len(frage.strip()) >= 3:
        try:
            vorschlaege = fm.suche(frage.strip())
        except Exception as fehler:
            st.error(T["suchfehler"].format(fehler=fehler))
            st.stop()
        if not vorschlaege:
            st.warning(T["nichts"])
        for i, v in enumerate(vorschlaege):
            zeichen = "🏢" if v["ist_firma"] else "📍"
            st.button(f"{zeichen} **{v['name']}** · {v['adresse']}", key=f"v{i}_{v['osm']}",
                      width="stretch", on_click=waehle, args=(v,))
    st.stop()

f = st.session_state["firma"]
links, rechts = st.columns([3, 2])
with links:
    feld(st.text_input, f, "firmenname", T["name"])
    st.markdown(f"📍 {f['adresse'] or f['name']}")
    st.button(T["aendern"], icon=":material/search:", on_click=andere_firma)
    with st.expander(T["korrigieren"]):
        eingabe = feld(st.text_input, f, "koordinaten", T["koordinaten"])
        if eingabe.strip():
            try:
                breite, laenge = (float(x) for x in eingabe.split(","))
                assert 47 <= breite <= 56 and 5 <= laenge <= 16
                f["lat"], f["lon"] = breite, laenge
            except (ValueError, AssertionError):
                st.warning(T["koordinaten_fehler"])
karte_platz = rechts.empty()

# Schritt 2: Betrieb verstehen, frei aenderbar
st.subheader(T["s_betrieb"])
if f["neu"]:
    with st.spinner(T["verstehen"]):
        verstehe(f)

w1, w2 = st.columns([4, 1], vertical_alignment="bottom")
with w1:
    feld(st.text_input, f, "website", T["website"])
if w2.button(T["lesen"], width="stretch", disabled=not f["website"].strip()):
    f.update(neu=True, uid=neue_uid())
    st.rerun()
if sp.eingabe_moeglich():
    aufnahme = st.audio_input(T["sprechen"], key=f"aufnahme_{f['uid']}_{sprache}")
    if not sp.erkennung_lokal():
        st.caption(T["stimme_online"])
    if aufnahme is not None:
        with st.spinner(T["zuhoeren"]):
            gesagt = sp.transkribiere(aufnahme.getvalue())
        if gesagt is None:
            st.warning(T["stimme_fehler"])
        elif not gesagt:
            st.warning(T["nichts_verstanden"])
        else:
            # Automatisch erzeugten Text ersetzen, eigenen Text ergaenzen
            ersetzt = f["quelle"] in ("quelle_ki", "quelle_web") or not f["beschreibung"].strip()
            text = gesagt if ersetzt else f"{f['beschreibung'].strip()} {gesagt}"
            gefunden = fm.bereiche_erkennen(text)
            modell = fm.ki_modell()
            if modell:
                try:
                    with st.spinner(T["verstehen"]):
                        gefunden += fm.ki_profil(modell, f["firmenname"], f["adresse"], "",
                                                 text, KI_SPRACHE)[1]
                except Exception:
                    pass
            f.update(beschreibung=text, erkannt_fuer=text, quelle="quelle_stimme",
                     bereiche=list(dict.fromkeys(gefunden)) or f["bereiche"], uid=neue_uid())
            st.rerun()

feld(st.text_area, f, "beschreibung", T["beschreibung"],
     placeholder=T["beschreibung_beispiel"], height=100)
if f["quelle"]:
    st.caption(T[f["quelle"]])

if f["beschreibung"] != f["erkannt_fuer"]:              # Nutzer hat den Text geaendert
    gefunden = fm.bereiche_erkennen(f["beschreibung"])
    modell = fm.ki_modell()
    if modell and f["beschreibung"].strip():
        # Stichworte finden nur Woerter; die KI versteht auch "Holz im Hof" als Lager im Freien
        try:
            with st.spinner(T["verstehen"]):
                gefunden = list(dict.fromkeys(gefunden + fm.ki_profil(
                    modell, f["firmenname"], f["adresse"], "", f["beschreibung"], KI_SPRACHE)[1]))
        except Exception:
            pass
    f.update(erkannt_fuer=f["beschreibung"], quelle="", bereiche=gefunden or f["bereiche"], uid=neue_uid())
    st.rerun()

feld(st.multiselect, f, "bereiche", T["bereiche"], options=list(MASSNAHMEN),
     placeholder=T["auswahl"], format_func=lambda b: T["betriebe"].get(b, b))

with st.sidebar:
    st.header(T["einstellungen"])
    hitze_grenze = st.slider(T["hitze_ab"], 25.0, 35.0, 30.0, 0.5, key="hitze")
    regen_grenze = st.slider(T["regen_ab"], 10.0, 40.0, 20.0, 1.0, key="regen")
    frueher = st.slider(T["frueher"], 1950, 2000, (1961, 1990), key="frueher")
    spaeter = st.slider(T["spaeter"], 1990, 2025, (1996, 2025), key="spaeter")

lat, lon = f["lat"], f["lon"]
try:
    with st.spinner(T["laden"]):
        st_info = naechste_station(lade_stationen(), lat, lon)
        daten = lade_messwerte(st_info["id"])
except Exception as fehler:
    st.error(T["fehler"].format(fehler=fehler))
    st.stop()

with karte_platz.container():
    st.map(pd.DataFrame({"lat": [lat, st_info["lat"]], "lon": [lon, st_info["lon"]],
                         "farbe": ["#e0621f", "#2f7fe0"]}),
           color="farbe", size=max(60, st_info["km"] * 25), height=260)
    st.caption(T["punkte"])

if not f["bereiche"]:
    st.info(T["bereiche_fehlen"])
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


massnahmen = empfehlungen(f["bereiche"], tabelle)

# 1) Das Wichtigste in einem Satz
top = massnahmen[0][0]
a, b = werte(top)
if stufe(a, b) in ("mehr", "viel_mehr"):
    st.info("#### " + T["fazit_mehr"].format(
        symbol=GEFAHREN[top][1], name=T["namen"][GEFAHREN[top][0]], a=zahlen(a, b)[0], b=zahlen(a, b)[1]))
else:
    st.info("#### " + T["fazit_ruhig"])
st.caption(T["quelle"].format(station=st_info["name"], km=st_info["km"]))
if min(n_a, n_b) < 25:
    st.caption(T["wenig_jahre"].format(n_a=n_a, n_b=n_b))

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

# 3) Massnahmen in drei Stufen
st.header("✅ " + T["tun"])
rangfolge = [g for g, _ in massnahmen]
stufen = hp.plan(f["bereiche"], rangfolge, VORRANG)
selbst = stufen["selbst"][0]
texte = {id(x): hp.text(x, "de", SPRACH_INDEX) for x in selbst}
# Die KI darf nur die Selbst-Massnahmen umformulieren, eine je Gefahr.
# Kosten, Programme und Versicherungen bleiben feste, gepruefte Texte.
gefahren_selbst = [x["gefahr"] for x in selbst]
modell = fm.ki_modell()
if (modell and f["beschreibung"].strip() and "alle" not in gefahren_selbst
        and len(set(gefahren_selbst)) == len(gefahren_selbst)):
    auftrag = (modell, f["beschreibung"].strip(),
               tuple((x["gefahr"], texte[id(x)]) for x in selbst), KI_SPRACHE)
    fertig = f.setdefault("ki", {})
    if auftrag not in fertig and st.button(T["ki_knopf"], type="primary"):
        try:
            with st.spinner(T["ki_laeuft"]):
                fertig[auftrag] = fm.ki_massnahmen(*auftrag)
        except Exception:
            st.warning(T["ki_fehler"])
        else:
            st.rerun()
    if auftrag in fertig:
        texte = {id(x): fertig[auftrag].get(x["gefahr"], texte[id(x)]) for x in selbst}
        st.caption(T["ki_hinweis"])


def zeige(x, eigener_text=None):
    symbol = GEFAHREN[x["gefahr"]][1] if x["gefahr"] in GEFAHREN else "📣"
    st.markdown(f"{symbol} **{eigener_text or hp.text(x, 'de', SPRACH_INDEX)}**")
    zeilen = []
    if x.get("kosten"):
        zeilen.append(f"{T['kosten']}: {hp.text(x, 'kosten', SPRACH_INDEX)}")
    if x.get("hilfe"):
        zeilen.append(hp.text(x, "hilfe", SPRACH_INDEX))
    if zeilen:
        st.caption("  \n".join(zeilen))


for spalte, stufe_name in zip(st.columns(3), hp.STUFEN):
    oben, weitere = stufen[stufe_name]
    with spalte.container(border=True, height="stretch"):
        st.subheader(T["stufe_titel"][stufe_name])
        st.caption(T["stufe_hilfe"][stufe_name])
        for x in oben:
            zeige(x, texte.get(id(x)) if stufe_name == "selbst" else None)
        if weitere:
            with st.expander(T["weitere"].format(n=len(weitere))):
                for x in weitere:
                    zeige(x)
        if stufe_name == "bank":
            st.caption("ℹ️ " + T["vorher"])
if "Landwirtschaft und Außenarbeit" in f["bereiche"]:
    st.caption("❄️ " + T["spaetfrost"])

# Fuer die Bank zaehlen nur Investitionen und Absicherung
fuer_bank = {k: oben + weitere for k, (oben, weitere) in stufen.items() if k != "selbst"}


def bank_zeile(x):
    teile = [hp.text(x, "de", SPRACH_INDEX)]
    for feld in ("kosten", "hilfe"):
        if x.get(feld):
            teile.append(hp.text(x, feld, SPRACH_INDEX))
    return " – ".join(teile)


# 4) Erklaeren lassen: Sprachassistent und Leitfaden fuer die Bank
firmenname = f["firmenname"].strip() or f["adresse"] or f["name"]
aktionen = [t.rstrip(". ") for t in texte.values()] + [
    hp.text(x, "de", SPRACH_INDEX) for x in stufen["bank"][0] + stufen["absichern"][0]]
zahlensaetze = [T["bank_zahl"].format(
    name=T["namen"][spalte], a=zahlen(*werte(g))[0], b=zahlen(*werte(g))[1],
    frueher=label_a, spaeter=label_b) for g, (spalte, _, _) in GEFAHREN.items()]
bankpunkte = [T["bank_pruefung"].format(station=st_info["name"], km=st_info["km"]),
              *zahlensaetze,
              T["bank_invest"].format(liste="; ".join(
                  hp.text(x, "de", SPRACH_INDEX) for x in stufen["bank"][0])),
              T["bank_schutz"].format(liste="; ".join(
                  hp.text(x, "de", SPRACH_INDEX) for x in stufen["absichern"][0])),
              T["vorher"], T["bank_grenze"]]
bankliste = "\n".join(f"- {punkt}" for punkt in bankpunkte)

st.header("🎧 " + T["assistent"])
agent = sp.einstellung("ELEVENLABS_AGENT_ID")
if agent:
    sp.assistent(agent, {
        "opening_line": T["begruessung"].format(firma=firmenname),
        "language": "German" if sprache == "Deutsch" else "English",
        "company_name": firmenname,
        "company_location": f["adresse"] or f["name"],
        "business_description": f["beschreibung"].strip() or ", ".join(
            T["betriebe"].get(x, x) for x in f["bereiche"]),
        "weather_facts": " ".join([T["bank_pruefung"].format(
            station=st_info["name"], km=st_info["km"]), *zahlensaetze, T["bank_grenze"]]),
        "recommended_actions": " ".join(f"{i}. {x}." for i, x in enumerate(aktionen, 1)),
        "bank_talking_points": " ".join(bankpunkte),
    }, T["gespraech"], "de" if sprache == "Deutsch" else "en", key=f"stimme_{f['uid']}")
    st.caption(T["assistent_hinweis"])
else:
    st.caption(T["assistent_fehlt"])
with st.expander("🏦 " + T["bank"]):
    st.markdown(bankliste)

# 5) Verlauf
st.header("📊 " + T["verlauf"])
gewaehlt = auswahl(
    st.radio, "verlauf", T["verlauf"], list(GEFAHREN), horizontal=True,
    label_visibility="collapsed",
    format_func=lambda g: f"{GEFAHREN[g][1]} {T['namen'][GEFAHREN[g][0]]}")
st.altair_chart(verlauf_diagramm(kz, GEFAHREN[gewaehlt][0], frueher, spaeter,
                                 GEFAHREN[gewaehlt][2], T["jahr"], T["tage"]), width="stretch")
st.caption(T["verlauf_hilfe"].format(frueher=label_a, spaeter=label_b))

# 6) Bericht und Details
anzeige = tabelle.rename(index=T["namen"], columns=T["namen"])
bericht = T["bericht"].format(
    firma=firmenname, adresse=f"{f['adresse'] or f['name']} ({lat:.5f}, {lon:.5f})",
    beschreibung=" ".join(f["beschreibung"].split()) or "-",
    betrieb=", ".join(T["betriebe"].get(x, x) for x in f["bereiche"]),
    station=st_info["name"], id=st_info["id"], km=st_info["km"],
    tabelle=anzeige.to_markdown(), hitze=hitze_grenze, regen=regen_grenze,
    liste="\n\n".join(
        f"### {T['stufe_titel'][k]}\n\n" + "\n".join(f"- {bank_zeile(x)}" for x in liste_)
        for k, liste_ in fuer_bank.items() if liste_) + f"\n\n_{T['vorher']}_")
bericht += f"\n## {T['bank']}\n\n{bankliste}\n\n{T['checkliste']}"
dateiname = re.sub(r"\W+", "_", firmenname.lower()).strip("_")
st.download_button(T["download"], bericht, type="primary",
                   file_name=f"{T['datei']}_{dateiname}.md")

with st.expander(T["details"]):
    st.dataframe(anzeige, width="stretch")
    st.caption(T["methode"].format(
        station=st_info["name"], id=st_info["id"], von=st_info["von"], bis=st_info["bis"],
        n_a=n_a, n_b=n_b))
