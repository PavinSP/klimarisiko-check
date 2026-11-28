"""
Risikobewertung je Gefahr (regelbasiert, nachvollziehbar).

Risiko-Punkte = Gefaehrdung am Standort (0-3) + Anfaelligkeit des Betriebs (0-2)
  Gefaehrdung   = Stufe nach Tagen pro Jahr im juengeren Zeitraum (0-2)
                  +1 bei signifikant steigendem Trend, -1 bei signifikant fallendem
                  (begrenzt auf 0-3)
  Anfaelligkeit = hoechster Wert der gewaehlten Bereiche (0-2)
                  +-1 aus dem Interview (interview.py), begrenzt auf 0-3
  Bewertung     = 0-1 niedrig, 2-3 mittel, 4-5 hoch

Die Stufen sind fuer die Standardschwellen ausgelegt (30 °C, 0 °C, 20 mm).
"""

# Gefahr -> Kennzahl aus klimadaten und Grenzen fuer Stufe 1 und 2 (Tage pro Jahr)
GEFAHREN = {
    "hitze": {"kennzahl": "hitzetage", "grenzen": (8, 15)},
    "regen": {"kennzahl": "starkregentage", "grenzen": (2, 4)},
    "frost": {"kennzahl": "frosttage", "grenzen": (60, 90)},
}

# 0 = kaum betroffen, 1 = betroffen, 2 = stark betroffen (Einschaetzung des Teams)
ANFAELLIGKEIT = {
    "Werkhalle":                      {"hitze": 2, "regen": 1, "frost": 0},
    "Lager im Freien":                {"hitze": 1, "regen": 2, "frost": 1},
    "Baustellen":                     {"hitze": 2, "regen": 1, "frost": 2},
    "Fuhrpark":                       {"hitze": 1, "regen": 1, "frost": 2},
    "Büro und Kundenräume":           {"hitze": 1, "regen": 1, "frost": 0},
    "Landwirtschaft und Außenarbeit": {"hitze": 2, "regen": 2, "frost": 2},
}

STUFEN = ("niedrig", "mittel", "hoch")


def bewerte(kennzahlen, bereiche, anpassung=None):
    """Risiko je Gefahr, hoechstes zuerst.

    kennzahlen: ergebnis["kennzahlen"] aus klimadaten.zusammenfassung()
    bereiche:   Liste der Bereiche des Betriebs (oder ein einzelner Bereich)
    anpassung:  {gefahr: -1/0/+1} aus dem Interview, optional
    """
    anpassung = anpassung or {}
    if isinstance(bereiche, str):
        bereiche = [bereiche]
    if not bereiche:
        raise ValueError("Mindestens ein Bereich noetig.")
    bewertungen = []
    for gefahr, g in GEFAHREN.items():
        k = kennzahlen[g["kennzahl"]]
        stufe = sum(k["aktuell"] > grenze for grenze in g["grenzen"])
        t = k["trend"]
        richtung = 0
        if t and t["signifikant"] and t["pro_jahrzehnt"] != 0:
            richtung = 1 if t["pro_jahrzehnt"] > 0 else -1
        gefaehrdung = max(0, min(3, stufe + richtung))
        basis = max(ANFAELLIGKEIT[b][gefahr] for b in bereiche)
        anfaelligkeit = max(0, min(3, basis + anpassung.get(gefahr, 0)))
        punkte = gefaehrdung + anfaelligkeit
        bewertungen.append({
            "gefahr": gefahr,
            "bewertung": STUFEN[0] if punkte <= 1 else STUFEN[1] if punkte <= 3 else STUFEN[2],
            "punkte": punkte,
            "gefaehrdung": gefaehrdung,
            "anfaelligkeit": anfaelligkeit,
            "anfaelligkeit_basis": basis,
            "richtung": richtung,
        })
    return sorted(bewertungen, key=lambda b: (b["punkte"], b["gefaehrdung"]), reverse=True)
