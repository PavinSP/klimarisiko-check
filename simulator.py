"""
Was waere, wenn? Massnahmen auswaehlen und ihre moegliche Wirkung durchrechnen.

Rechenweg (alles nachvollziehbar, keine KI):
  Belastung je Gefahr  = Tage pro Jahr (DWD, juengerer Zeitraum) x Kosten pro Tag (Schaetzung
                         des Betriebs, Beispielwert vorbelegt)
  Massnahmen wirken nur auf ihre eigene Gefahr; mehrere auf dieselbe Gefahr multiplizieren
  sich:  Rest = Belastung x (1 - w1) x (1 - w2) ...  So bleibt die Minderung unter 100 %.
  Ersparnis = vorher - nachher, Amortisation = Investition / Ersparnis x 12 Monate.

Kosten und Wirkungen unten sind Beispielwerte bzw. Annahmen des Teams. Sie lassen sich in
der App aendern und werden dort als Annahmen gekennzeichnet.
"""

import hashlib

import altair as alt
import pandas as pd
import streamlit as st

import risiko

GEFAHREN = ("hitze", "regen", "frost")

# Kosten pro betroffenem Tag fuer einen "betroffenen" Betrieb (Anfaelligkeit 1) in Euro.
# Je Anfaelligkeit (risiko.ANFAELLIGKEIT: 0, 1, 2) mal 0, 1 oder 2. Annahme des Teams.
TAGESKOSTEN = {"hitze": 250, "regen": 1000, "frost": 25}

# Beispielkosten (Euro) und angenommene Minderung (0-1) je Massnahme, Schluessel = Text "de"
# aus handlungsplan.py. Kostenbasis, wo vorhanden, aus docs/quellen-massnahmen.md.
WERTE = {
    # Fuer alle
    "Starkregen-Hinweiskarte des LfU für den eigenen Standort ansehen": (0, .05),
    # Werkhalle
    "Hitzeplan: nachts lüften, tagsüber beschatten, schwere Arbeit früh, Wasser bereitstellen": (300, .15),
    "Dachrinnen und Abläufe reinigen, Ware und Elektrik vom Boden hochstellen": (200, .15),
    "Leitungen und Tore in ungeheizten Bereichen vor Frost schützen": (400, .30),
    "Außenliegenden Sonnenschutz oder Sonnenschutzfolie für die Halle": (2500, .25),   # ~50 m² Folie
    "Effiziente Kühlung mit natürlichem Kältemittel": (12000, .50),
    "Rückstausicherung oder Hebeanlage einbauen (zweimal im Jahr warten)": (1500, .30),
    "Dach begrünen: kühlt die Halle und hält Regenwasser zurück": (10500, .15),       # ~300 m² à 35 €
    # Lager im Freien
    "Stapel auf Kanthölzer oder Paletten, abdecken, Abflusswege freihalten": (400, .25),
    "Hitzeempfindliche Ware in den Schatten stellen": (100, .20),
    "Frostempfindliches wie Mörtel und Farben vor dem Winter nach innen bringen": (0, .40),
    "Überdachte Lagerfläche oder Schleppdach bauen": (15000, .60),
    "Lagerfläche befestigen und entwässern": (8000, .30),
    # Baustellen
    "An Hitzetagen 1–2 Stunden früher anfangen, schwere Arbeit morgens, feste Trinkpausen": (0, .20),
    "DWD-Warnungen in die Tagesplanung aufnehmen, Puffertage einplanen": (0, .15),
    "Beton erst ab +5 °C einbauen, einhausen und länger nachbehandeln": (500, .30),
    "Pausenzelte, Beschattung und Kühlwesten anschaffen": (2000, .25),
    # Fuhrpark
    "Im Schatten parken, Touren in kühlere Stunden legen, Reifen und Kühlwasser prüfen": (0, .15),
    "Ausweichrouten festlegen und Fahrer bei Unwetterwarnung informieren": (0, .15),
    "Winterreifen und Batterie früher im Jahr prüfen": (0, .20),
    "Standklimaanlagen und Kühlketten-Überwachung nachrüsten": (4000, .40),
    # Buero und Kundenraeume
    "Früh morgens lüften, Fenster beschatten, Verflüssiger von Kühlgeräten reinigen und beschatten": (100, .15),
    "Technik, Akten und Ware nicht auf den Boden, Daten extern sichern": (300, .30),
    "Wege und Eingang früh räumen, Leitungen vor Frost schützen": (100, .25),
    "Kühl- oder Klimaanlage mit natürlichem Kältemittel": (6000, .50),
    "Außenliegenden Sonnenschutz anbringen": (3000, .25),
    "Rückstausicherung für Keller und Eingang einbauen": (1500, .35),
    "Notstrom für Kühlung, von einer Fachfirma passend ausgelegt": (5000, .15),
    # Landwirtschaft und Aussenarbeit
    "Frostrute stehen lassen: laut LWG günstig und deutlich weniger Spätfrostschaden": (200, .25),
    "Arbeit in die kühlen Stunden legen, Wasser und Schatten sichern": (0, .15),
    "Boden begrünen und bedeckt halten, damit er nicht abgeschwemmt wird": (500, .20),
    "Windmaschine gegen Spätfrost": (30000, .50),                                      # LWG: ab 30.000 €
    "Frostschutzdraht in den Rebzeilen": (10000, .40),                                 # LWG: ca. 10.000 €/ha
}


# ----------------------------------------------------------------------
# Rechnung (ohne Streamlit, getestet in test_simulator.py)
# ----------------------------------------------------------------------
def simuliere(belastung, massnahmen):
    """belastung: {gefahr: Euro pro Jahr}; massnahmen: gewaehlte [{gefahr, kosten, wirkung}].

    Gibt vorher, nachher, ersparnis, investition, amortisation_monate (None ohne Ersparnis),
    minderung (0-1) und rest je Gefahr zurueck."""
    rest = {g: max(0.0, float(w)) for g, w in belastung.items()}
    investition = 0.0
    for m in massnahmen:
        investition += max(0.0, float(m["kosten"]))
        if m["gefahr"] in rest:
            rest[m["gefahr"]] *= 1 - min(1.0, max(0.0, float(m["wirkung"])))
    vorher = sum(max(0.0, float(w)) for w in belastung.values())
    nachher = sum(rest.values())
    ersparnis = vorher - nachher
    return {
        "vorher": vorher,
        "nachher": nachher,
        "ersparnis": ersparnis,
        "investition": investition,
        "amortisation_monate": investition / ersparnis * 12 if ersparnis > 0 else None,
        "minderung": ersparnis / vorher if vorher > 0 else 0.0,
        "rest": rest,
    }


def tageskosten(bereiche):
    """Beispielwert Euro pro betroffenem Tag, je nach Anfaelligkeit der Bereiche."""
    return {g: TAGESKOSTEN[g] * max(risiko.ANFAELLIGKEIT[b][g] for b in bereiche)
            for g in GEFAHREN}


def kandidaten(stufen):
    """Massnahmen aus dem Handlungsplan, die eine Gefahr mindern: erst 'selbst', dann 'bank'.
    Versicherungen ('absichern') verlagern Schaeden, statt sie zu mindern."""
    liste = []
    for stufe in ("selbst", "bank"):
        for x in stufen[stufe][0]:
            if x["gefahr"] in GEFAHREN and x not in liste:
                liste.append(x)
    return liste


# ----------------------------------------------------------------------
# Texte
# ----------------------------------------------------------------------
TEXTE = {
    "Deutsch": {
        "titel": "🧮 Was wäre, wenn?",
        "hilfe": "Haken Sie Maßnahmen an und sehen Sie, wie viel Ihrer wetterbedingten Kosten "
                 "Sie vermeiden könnten, was es kostet und wann es sich rechnet.",
        "belastung": "Ihre wetterbedingten Kosten pro Jahr (Schätzung)",
        "belastung_hilfe": "Tage aus den DWD-Daten, Kosten pro Tag aus Ihrer Erfahrung, z. B. "
                           "Ausfall, Schäden, Mehrarbeit. Vorbelegt sind Beispielwerte.",
        "namen": {"hitze": "Hitzetage", "regen": "Starkregentage", "frost": "Frosttage"},
        "tage": "{tage} Tage pro Jahr ({zeitraum})",
        "pro_tag": "€ pro betroffenem Tag",
        "summe_gefahr": "= {wert} pro Jahr",
        "massnahmen": "Maßnahmen auswählen",
        "kosten": "Kosten €",
        "wirkung": "Minderung %",
        "wirkung_hilfe": "Um wie viel Prozent diese Maßnahme die Kosten dieser Gefahr senkt "
                         "(Annahme).",
        "vorher": "Kosten pro Jahr ohne Maßnahmen",
        "nachher": "Geschätzte Kosten pro Jahr mit Maßnahmen",
        "investition": "Investition",
        "ersparnis": "Mögliche Ersparnis pro Jahr",
        "amortisation": "Rechnet sich nach",
        "minderung": "Minderung",
        "monate": "{n} Monaten",
        "jahre": "{n} Jahren",
        "nie": "–",
        "sofort": "sofort",
        "keine_belastung": "Tragen Sie oben Kosten pro Tag ein, um die Wirkung zu sehen.",
        "hinweis": "Annahmen: Kosten und Wirkung sind Beispielwerte des Teams, keine Prognose. "
                   "Echte Einsparungen brauchen eine Prüfung vor Ort und Angebote.",
        "vorgewaehlt": "Vorausgewählt, weil das Gespräch mit dem KI-Berater hier eine "
                       "ungeschützte Stelle gefunden hat.",
        "szenario": "Szenario (Annahmen): {liste} für zusammen {investition}; geschätzte "
                    "Entlastung {ersparnis} pro Jahr ({minderung}), rechnet sich nach etwa "
                    "{amortisation}. Kosten und Wirkung prüfen wir mit Angeboten.",
    },
    "English": {
        "titel": "🧮 What if?",
        "hilfe": "Tick measures to see how much of your weather-related costs you could avoid, "
                 "what it costs and when it pays back.",
        "belastung": "Your weather-related costs per year (estimate)",
        "belastung_hilfe": "Days from DWD data, cost per day from your experience, e.g. downtime, "
                           "damage, extra work. Example values are pre-filled.",
        "namen": {"hitze": "Hot days", "regen": "Heavy rain days", "frost": "Frost days"},
        "tage": "{tage} days a year ({zeitraum})",
        "pro_tag": "€ per affected day",
        "summe_gefahr": "= {wert} a year",
        "massnahmen": "Select measures",
        "kosten": "Cost €",
        "wirkung": "Reduction %",
        "wirkung_hilfe": "By how many percent this measure lowers the costs of this hazard "
                         "(assumption).",
        "vorher": "Cost per year without measures",
        "nachher": "Estimated cost per year with measures",
        "investition": "Investment",
        "ersparnis": "Potential savings per year",
        "amortisation": "Pays back after",
        "minderung": "Reduction",
        "monate": "{n} months",
        "jahre": "{n} years",
        "nie": "–",
        "sofort": "immediately",
        "keine_belastung": "Enter a cost per day above to see the effect.",
        "hinweis": "Assumptions: costs and effects are the team's example values, not a "
                   "forecast. Real savings need an on-site check and quotes.",
        "vorgewaehlt": "Pre-selected because the AI advisor found an unprotected weak point here.",
        "szenario": "Scenario (assumptions): {liste} for {investition} in total; estimated relief "
                    "of {ersparnis} a year ({minderung}), paying back after about {amortisation}. "
                    "We will check costs and effects with quotes.",
    },
}


def euro(wert, sprache):
    text = f"{wert:,.0f}"
    return (text.replace(",", ".") + " €") if sprache == "Deutsch" else "€" + text


def dauer(monate, T, sprache):
    if monate is None:
        return T["nie"]
    if monate == 0:                     # kostenlose Massnahme mit Wirkung
        return T["sofort"]
    if monate < 24:
        n = f"{monate:.1f}"
        return T["monate"].format(n=n.replace(".", ",") if sprache == "Deutsch" else n)
    n = f"{monate / 12:.1f}"
    return T["jahre"].format(n=n.replace(".", ",") if sprache == "Deutsch" else n)


def _id(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:8]


# ----------------------------------------------------------------------
# Oberflaeche
# ----------------------------------------------------------------------
def _balken(vorher, nachher, T, sprache):
    df = pd.DataFrame({
        "was": [T["vorher"], T["nachher"]], "wert": [vorher, nachher],
        "text": [euro(vorher, sprache), euro(nachher, sprache)],
        "farbe": ["#d9675f", "#4f9d74"]})
    basis = alt.Chart(df).encode(
        y=alt.Y("was:N", sort=None, title=None, axis=alt.Axis(labelLimit=320, labelFontSize=13,
                                                                ticks=False, domain=False)),
        x=alt.X("wert:Q", axis=None, scale=alt.Scale(domain=[0, max(vorher, 1) * 1.18])))
    balken = basis.mark_bar(height=26, cornerRadiusEnd=4).encode(
        color=alt.Color("farbe:N", scale=None),
        tooltip=[alt.Tooltip("was:N", title=" "), alt.Tooltip("text:N", title=" ")])
    werte = basis.mark_text(align="left", dx=8, fontSize=15, fontWeight="bold",
                            color="#191919").encode(text="text:N")
    return (balken + werte).properties(height=110)


def zeige(firma, tage, zeitraum, stufen, sprache, sprach_index, symbole):
    """Abschnitt 'Was waere, wenn?'. Gibt Saetze fuer das Bankgespraech zurueck (leer, wenn
    nichts gewaehlt ist).

    firma      st.session_state["firma"] (Bereiche, uid, optional 'schwachstellen')
    tage       {gefahr: Tage pro Jahr im juengeren Zeitraum}
    stufen     Ergebnis von handlungsplan.plan(...)
    """
    T = TEXTE[sprache]
    ablage = firma.setdefault("simulator", {})

    def feld(widget, name, label, standard, **kwargs):
        key = f"sim_{name}_{firma.get('uid', 0)}_{sprache}"
        if key not in st.session_state:
            st.session_state[key] = ablage.get(name, standard)
        ablage[name] = widget(label, key=key, **kwargs)
        return ablage[name]

    st.header(T["titel"])
    st.caption(T["hilfe"])

    # 1) Belastung je Gefahr
    st.subheader(T["belastung"])
    st.caption(T["belastung_hilfe"])
    standard = tageskosten(firma["bereiche"])
    belastung = {}
    for spalte, g in zip(st.columns(3), GEFAHREN):
        with spalte.container(border=True):
            st.markdown(f"**{symbole[g]} {T['namen'][g]}**")
            tage_text = f"{tage[g]:.0f}" if tage[g] >= 5 else f"{tage[g]:.1f}"
            st.caption(T["tage"].format(tage=tage_text.replace(".", ",") if sprache == "Deutsch"
                                        else tage_text, zeitraum=zeitraum))
            pro_tag = feld(st.number_input, f"tag_{g}", T["pro_tag"], standard[g],
                           min_value=0, max_value=1_000_000, step=50)
            belastung[g] = tage[g] * pro_tag
            st.markdown(T["summe_gefahr"].format(wert=euro(belastung[g], sprache)))

    # 2) Massnahmen
    st.subheader(T["massnahmen"])
    ungeschuetzt = {s["gefahr"] for s in firma.get("schwachstellen", [])
                    if s.get("status") == "ungeschuetzt"}
    kopf = st.columns([6, 2, 2])
    kopf[1].caption(T["kosten"])
    kopf[2].caption(T["wirkung"], help=T["wirkung_hilfe"])
    gewaehlt, erster = [], set()
    for x in kandidaten(stufen):
        kosten0, wirkung0 = WERTE.get(x["de"], (0, 0.0))
        vor = x["gefahr"] in ungeschuetzt and x["gefahr"] not in erster
        if vor:
            erster.add(x["gefahr"])
        mid = _id(x["de"])
        z = st.columns([6, 2, 2], vertical_alignment="center")
        text = x["de"] if sprach_index == 0 else x["en"]
        with z[0]:
            an = feld(st.checkbox, f"an_{mid}", f"{symbole[x['gefahr']]} {text}", vor,
                      help=T["vorgewaehlt"] if vor else None)
        with z[1]:
            kosten = feld(st.number_input, f"kosten_{mid}", T["kosten"], kosten0, min_value=0,
                          max_value=10_000_000, step=100, label_visibility="collapsed")
        with z[2]:
            wirkung = feld(st.number_input, f"wirkung_{mid}", T["wirkung"], round(wirkung0 * 100),
                           min_value=0, max_value=100, step=5, label_visibility="collapsed")
        if an:
            gewaehlt.append({"gefahr": x["gefahr"], "kosten": kosten, "wirkung": wirkung / 100,
                             "text": text})

    # 3) Ergebnis
    ergebnis = simuliere(belastung, gewaehlt)
    if ergebnis["vorher"] <= 0:
        st.info(T["keine_belastung"])
        st.caption(T["hinweis"])
        return []
    st.altair_chart(_balken(ergebnis["vorher"], ergebnis["nachher"], T, sprache), width="stretch")
    prozent = f"{ergebnis['minderung'] * 100:.1f}"
    prozent = prozent.replace(".", ",") + " %" if sprache == "Deutsch" else prozent + "%"
    m = st.columns(4)
    m[0].metric(T["investition"], euro(ergebnis["investition"], sprache))
    m[1].metric(T["ersparnis"], euro(ergebnis["ersparnis"], sprache))
    m[2].metric(T["amortisation"], dauer(ergebnis["amortisation_monate"], T, sprache))
    m[3].metric(T["minderung"], prozent)
    st.caption("⚠️ " + T["hinweis"])

    if not gewaehlt:
        return []
    return [T["szenario"].format(
        liste="; ".join(x["text"] for x in gewaehlt),
        investition=euro(ergebnis["investition"], sprache),
        ersparnis=euro(ergebnis["ersparnis"], sprache), minderung=prozent,
        amortisation=dauer(ergebnis["amortisation_monate"], T, sprache))]
