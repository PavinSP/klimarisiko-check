"""
Handlungsplan: Massnahmen in drei Stufen, auf Deutsch und Englisch.

  selbst     Sofort selbst umsetzbar, wenig Geld, keine Bank noetig
  bank       Investition: mit Bank oder Foerderprogramm finanzieren
  absichern  Versicherung, Vertraege, Notfallplan

Nur 'bank' und 'absichern' kommen in den Bericht fuer das Bankgespraech.
Kosten und Programme stammen aus der Recherche vom 28.11.2026 (Quellen in
docs/quellen-massnahmen.md). Die KI veraendert hier nichts: Diese Texte sind fest.
"""

# Foerderprogramme und Hilfen (Deutsch, English). Konditionen aendern sich,
# deshalb im Text immer "pruefen" und "vor Projektbeginn beantragen".
KKR = ("Bundesförderung für Kälte- und Klimaanlagen mit natürlichem Kältemittel: "
       "bis 50 % Zuschuss, Antrag bis 31.12.2026",
       "Federal grant for cooling and air conditioning with natural refrigerants: "
       "up to 50%, apply by 31 Dec 2026")
BEG = ("BEG-Zuschuss für Sonnenschutz prüfen (Energieberatung nötig)",
       "Check the federal BEG grant for sun protection (needs an energy adviser)")
KFW_UMWELT = ("KfW-Umweltprogramm 240/241 (Kredit über die Hausbank, deckt auch "
              "Anpassungsmaßnahmen; Richtlinie bis 31.12.2026) oder LfA-Universalkredit",
              "KfW environmental programme 240/241 (loan via your bank, also covers "
              "adaptation; rules run to 31 Dec 2026) or LfA Universalkredit")
LFA = ("LfA-Universalkredit oder ERP-Förderkredit KMU über die Hausbank",
       "LfA Universalkredit or ERP-Förderkredit KMU via your bank")
BG_BAU = ("BG BAU Arbeitsschutzprämie: z. B. 50 % je Pausenzelt (max. 500 €), "
          "30 % für Beschattung (max. 200 €), 50 % je Kühlweste (max. 100 €)",
          "BG BAU safety bonus: e.g. 50% per rest tent (max. €500), 30% for shading "
          "(max. €200), 50% per cooling vest (max. €100)")
BAYVOW = ("Bayern zahlt bis 50 % der Prämie (BayVOW, Antrag im iBALIS-Mehrfachantrag "
          "bis 15. Mai)",
          "Bavaria pays up to 50% of the premium (BayVOW, apply in the iBALIS "
          "application by 15 May)")
ANGEBOT = ("Angebot einholen", "Get a quote")


def m(stufe, gefahr, de, en, kosten=None, hilfe=None, zuerst=False):
    return {"stufe": stufe, "gefahr": gefahr, "de": de, "en": en,
            "kosten": kosten, "hilfe": hilfe, "zuerst": zuerst}


# Fuer jeden Betrieb, egal welcher Bereich
ALLE = [
    m("selbst", "regen",
      "Starkregen-Hinweiskarte des LfU für den eigenen Standort ansehen",
      "Check the LfU heavy rain map for your own site"),
    m("selbst", "alle",
      "Unwetter- und Hitzewarnungen des DWD abonnieren (WarnWetter-App)",
      "Subscribe to DWD storm and heat warnings (WarnWetter app)"),
    m("absichern", "regen",
      "Elementarschadenversicherung für Gebäude und Inhalt abschließen",
      "Take out natural hazard insurance for building and contents", zuerst=True,
      hilfe=("Bayern zahlt grundsätzlich keine Soforthilfe für versicherbare Schäden",
             "As a rule, Bavaria pays no emergency aid for insurable damage")),
    m("absichern", "regen",
      "Betriebsunterbrechung mit Naturgefahren-Baustein versichern",
      "Insure business interruption including natural hazards",
      hilfe=("Zahlt nur, wenn Naturgefahren auch im Inhalt versichert sind",
             "Only pays if natural hazards are also covered for contents")),
]

KATALOG = {
    "Werkhalle": [
        m("selbst", "hitze",
          "Hitzeplan: nachts lüften, tagsüber beschatten, schwere Arbeit früh, Wasser bereitstellen",
          "Heat plan: air out at night, shade by day, heavy work early, provide water"),
        m("selbst", "regen",
          "Dachrinnen und Abläufe reinigen, Ware und Elektrik vom Boden hochstellen",
          "Clean gutters and drains, raise stock and electrics off the floor"),
        m("selbst", "frost",
          "Leitungen und Tore in ungeheizten Bereichen vor Frost schützen",
          "Protect pipes and doors in unheated areas against frost"),
        m("bank", "hitze",
          "Außenliegenden Sonnenschutz oder Sonnenschutzfolie für die Halle",
          "External sun protection or solar film for the hall",
          kosten=("Folie ca. 10–120 €/m²", "Film approx. €10–120/m²"), hilfe=BEG),
        m("bank", "hitze",
          "Effiziente Kühlung mit natürlichem Kältemittel",
          "Efficient cooling with natural refrigerants",
          kosten=ANGEBOT, hilfe=KKR),
        m("bank", "regen",
          "Rückstausicherung oder Hebeanlage einbauen (zweimal im Jahr warten)",
          "Install backflow protection or a lifting station (service twice a year)",
          kosten=("Rückstauklappe ca. 25 € bis über 1.000 €, ohne Einbau",
                  "Backflow valve approx. €25 to over €1,000, excluding installation"),
          hilfe=KFW_UMWELT),
        m("bank", "hitze",
          "Dach begrünen: kühlt die Halle und hält Regenwasser zurück",
          "Green roof: cools the hall and holds back rainwater",
          kosten=("extensiv ca. 25–45 €/m²", "extensive approx. €25–45/m²"), hilfe=KFW_UMWELT),
        m("absichern", "hitze",
          "Hitze in die Gefährdungsbeurteilung aufnehmen: über 30 °C im Raum sind Maßnahmen Pflicht",
          "Add heat to the risk assessment: above 30 °C indoors, measures are mandatory",
          hilfe=("Arbeitsstättenregel ASR A3.5", "Workplace rule ASR A3.5")),
    ],
    "Lager im Freien": [
        m("selbst", "regen",
          "Stapel auf Kanthölzer oder Paletten, abdecken, Abflusswege freihalten",
          "Raise stacks on timber or pallets, cover them, keep drainage paths clear"),
        m("selbst", "hitze",
          "Hitzeempfindliche Ware in den Schatten stellen",
          "Move heat-sensitive goods into the shade"),
        m("selbst", "frost",
          "Frostempfindliches wie Mörtel und Farben vor dem Winter nach innen bringen",
          "Move frost-sensitive goods such as mortar and paint indoors before winter"),
        m("bank", "regen",
          "Überdachte Lagerfläche oder Schleppdach bauen",
          "Build a roofed storage area or lean-to roof",
          kosten=ANGEBOT, hilfe=KFW_UMWELT),
        m("bank", "regen",
          "Lagerfläche befestigen und entwässern",
          "Pave and drain the storage area",
          kosten=ANGEBOT, hilfe=LFA),
        m("absichern", "regen",
          "Mit dem Versicherer klären, ob Ware im Freien mitversichert ist",
          "Ask your insurer whether goods stored outdoors are covered"),
    ],
    "Baustellen": [
        m("selbst", "hitze",
          "An Hitzetagen 1–2 Stunden früher anfangen, schwere Arbeit morgens, feste Trinkpausen",
          "On hot days start 1–2 hours earlier, do heavy work in the morning, fixed drinking breaks"),
        m("selbst", "regen",
          "DWD-Warnungen in die Tagesplanung aufnehmen, Puffertage einplanen",
          "Build DWD warnings into daily planning and schedule buffer days"),
        m("selbst", "frost",
          "Beton erst ab +5 °C einbauen, einhausen und länger nachbehandeln",
          "Only place concrete from +5 °C, enclose it and cure it longer"),
        m("bank", "hitze",
          "Pausenzelte, Beschattung und Kühlwesten anschaffen",
          "Buy rest tents, shading and cooling vests",
          kosten=ANGEBOT, hilfe=BG_BAU),
        m("absichern", "frost",
          "Saison-Kurzarbeitergeld für wetterbedingten Ausfall nutzen (1.12. bis 31.3.)",
          "Use seasonal short-time pay for weather-related downtime (1 Dec to 31 Mar)",
          hilfe=("§ 101 SGB III, über die Arbeitsagentur", "§ 101 SGB III, via the employment agency")),
        m("absichern", "regen",
          "Wetterklauseln zu Fristen und Vertragsstrafen in Verträge aufnehmen",
          "Add weather clauses on deadlines and penalties to contracts"),
        m("absichern", "hitze",
          "Arbeitsmedizinische Vorsorge für UV-Strahlung anbieten (Pflicht bei viel Arbeit im Freien)",
          "Offer occupational health checks for UV exposure (required for a lot of outdoor work)"),
    ],
    "Fuhrpark": [
        m("selbst", "hitze",
          "Im Schatten parken, Touren in kühlere Stunden legen, Reifen und Kühlwasser prüfen",
          "Park in the shade, move routes to cooler hours, check tyres and coolant"),
        m("selbst", "regen",
          "Ausweichrouten festlegen und Fahrer bei Unwetterwarnung informieren",
          "Plan alternative routes and alert drivers when a storm warning comes"),
        m("selbst", "frost",
          "Winterreifen und Batterie früher im Jahr prüfen",
          "Check winter tyres and batteries earlier in the year"),
        m("bank", "hitze",
          "Standklimaanlagen und Kühlketten-Überwachung nachrüsten",
          "Retrofit parking air conditioning and cold chain monitoring",
          kosten=ANGEBOT, hilfe=LFA),
        m("absichern", "regen",
          "Kaskoschutz prüfen: Fahrten durch Hochwasser zahlt meist nur die Vollkasko",
          "Check your vehicle cover: driving through floodwater is usually only covered by fully comprehensive"),
    ],
    "Büro und Kundenräume": [
        m("selbst", "hitze",
          "Früh morgens lüften, Fenster beschatten, Verflüssiger von Kühlgeräten reinigen und beschatten",
          "Air out early, shade the windows, clean and shade the condensers of cooling units"),
        m("selbst", "regen",
          "Technik, Akten und Ware nicht auf den Boden, Daten extern sichern",
          "Keep IT, files and stock off the floor and back up data off-site"),
        m("selbst", "frost",
          "Wege und Eingang früh räumen, Leitungen vor Frost schützen",
          "Clear paths and the entrance early and protect pipes from frost"),
        m("bank", "hitze",
          "Kühl- oder Klimaanlage mit natürlichem Kältemittel",
          "Cooling or air conditioning with natural refrigerants",
          kosten=ANGEBOT, hilfe=KKR),
        m("bank", "hitze",
          "Außenliegenden Sonnenschutz anbringen",
          "Fit external sun protection",
          kosten=ANGEBOT, hilfe=BEG),
        m("bank", "regen",
          "Rückstausicherung für Keller und Eingang einbauen",
          "Install backflow protection for basement and entrance",
          kosten=("Rückstauklappe ca. 25 € bis über 1.000 €, ohne Einbau",
                  "Backflow valve approx. €25 to over €1,000, excluding installation"),
          hilfe=KFW_UMWELT),
        m("bank", "hitze",
          "Notstrom für Kühlung, von einer Fachfirma passend ausgelegt",
          "Backup power for cooling, sized by a specialist",
          kosten=ANGEBOT, hilfe=LFA),
        m("absichern", "hitze",
          "Notfallplan für Stromausfall und Kühlkette, Warenverderb beim Versicherer klären",
          "Emergency plan for power cuts and the cold chain; ask your insurer about spoiled goods"),
    ],
    "Landwirtschaft und Außenarbeit": [
        m("selbst", "frost",
          "Frostrute stehen lassen: laut LWG günstig und deutlich weniger Spätfrostschaden",
          "Leave a frost cane: cheap and, according to LWG, clearly less late-frost damage"),
        m("selbst", "hitze",
          "Arbeit in die kühlen Stunden legen, Wasser und Schatten sichern",
          "Work in the cooler hours and secure water and shade"),
        m("selbst", "regen",
          "Boden begrünen und bedeckt halten, damit er nicht abgeschwemmt wird",
          "Keep soil planted and covered so it doesn't wash away"),
        m("bank", "frost",
          "Windmaschine gegen Spätfrost",
          "Wind machine against late frost",
          kosten=("ab ca. 30.000 € für 1–5 ha (LWG)", "from approx. €30,000 for 1–5 ha (LWG)"),
          hilfe=LFA),
        m("bank", "frost",
          "Frostschutzdraht in den Rebzeilen",
          "Frost protection heating wire in the rows",
          kosten=("ca. 10.000 €/ha plus Generator (LWG)", "approx. €10,000/ha plus generator (LWG)"),
          hilfe=LFA),
        m("absichern", "frost",
          "Mehrgefahrenversicherung gegen Hagel, Frost, Sturm und Starkregen",
          "Multi-peril insurance against hail, frost, storm and heavy rain",
          hilfe=BAYVOW),
        m("absichern", "frost",
          "Hubschrauber-Einsatz für Frostnächte vertraglich sichern",
          "Contract a helicopter for frost nights",
          kosten=("ca. 250–400 €/ha je Einsatz (LWG)", "approx. €250–400/ha per use (LWG)")),
    ],
}

STUFEN = ("selbst", "bank", "absichern")


def plan(bereiche, rangfolge, vorrang, anzahl=3):
    """Massnahmen je Stufe, wichtigste zuerst.

    bereiche   gewaehlte Bereiche des Betriebs
    rangfolge  Gefahren, wichtigste zuerst (z. B. ["hitze", "frost", "regen"])
    vorrang    je Gefahr die Reihenfolge der Bereiche (VORRANG in klimacheck.py)

    Gibt {stufe: (oben, weitere)} zurueck: 'oben' sind bis zu `anzahl` Massnahmen,
    zuerst eine je Gefahr, 'weitere' der Rest.
    """
    rang = {g: i for i, g in enumerate(rangfolge)}
    rang["alle"] = len(rangfolge)
    kandidaten = []
    for g in rangfolge:
        for b in vorrang[g]:
            if b in bereiche:
                kandidaten += [x for x in KATALOG[b] if x["gefahr"] == g]
    for b in bereiche:
        kandidaten += [x for x in KATALOG[b] if x["gefahr"] not in rang or x["gefahr"] == "alle"]
    kandidaten += sorted(ALLE, key=lambda x: rang.get(x["gefahr"], 99))

    ergebnis = {}
    for stufe in STUFEN:
        liste, gesehen = [], set()
        for x in kandidaten:
            if x["stufe"] == stufe and x["de"] not in gesehen:
                gesehen.add(x["de"])
                liste.append(x)
        # zuerst je Gefahr die beste Massnahme, danach der Rest in Reihenfolge
        oben = [x for x in liste if x["zuerst"]][:anzahl]   # fuer die Bank unverzichtbar
        for g in rangfolge:
            if any(x["gefahr"] == g for x in oben):
                continue
            treffer = next((x for x in liste if x["gefahr"] == g and x not in oben), None)
            if treffer and len(oben) < anzahl:
                oben.append(treffer)
        for x in liste:
            if len(oben) >= anzahl:
                break
            if x not in oben:
                oben.append(x)
        oben.sort(key=lambda x: (not x["zuerst"], rang[x["gefahr"]], liste.index(x)))
        ergebnis[stufe] = (oben, [x for x in liste if x not in oben])
    return ergebnis


def text(x, feld, sprache_index):
    """Feld einer Massnahme in der gewaehlten Sprache ('de'/'en', 'kosten', 'hilfe')."""
    if feld in ("de", "en"):
        return x["de"] if sprache_index == 0 else x["en"]
    wert = x.get(feld)
    return wert[sprache_index] if wert else ""
