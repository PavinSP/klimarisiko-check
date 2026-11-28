"""
Klimarisiko-Bericht als PDF (formale Geschaeftsform, A4, Deutsch oder Englisch).

Nur Darstellung: alle Zahlen und Texte kommen fertig aus der App (klimacheck.py).
Schrift: Helvetica (eingebaut); Zeichen ausserhalb von Windows-1252 werden ersetzt.
"""

import io
import re

from reportlab.graphics.shapes import Circle, Drawing, Ellipse, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)

TEAL = colors.HexColor("#0f766e")
TEAL_HELL = colors.HexColor("#e6f4f1")
GRAU = colors.HexColor("#5b6b68")
LINIE = colors.HexColor("#c9d8d4")
RISIKO = {"hoch": colors.HexColor("#c0392b"), "mittel": colors.HexColor("#d98a1d"),
          "niedrig": colors.HexColor("#2e8b57")}
HAZARD_FARBE = {"hitze": colors.HexColor("#e0621f"), "regen": colors.HexColor("#2f7fe0"),
                "frost": colors.HexColor("#7c64dc")}

L = {   # Beschriftungen je Sprache
    0: {
        "titel": "Klimarisiko-Bericht", "unter": "Auswertung der Wetterentwicklung am Standort",
        "firma": "Unternehmen", "standort": "Standort", "taetigkeit": "Tätigkeit", "bereiche": "Bereiche",
        "datum": "Datum", "daten": "Datengrundlage", "seite": "Seite", "von": "von",
        "s1": "1. Zusammenfassung", "s2": "2. Messwerte und Entwicklung", "s3": "3. Risikobewertung",
        "s4": "4. Ergebnis der Betriebsbefragung", "s5": "5. Handlungsempfehlungen",
        "s6": "6. Szenario: Wirkung der gewählten Maßnahmen", "s7": "7. Vorbereitung auf das Bankgespräch",
        "s8": "8. Methodik, Datenquellen und Hinweise",
        "gefahr": "Gefahr", "risiko": "Risiko", "trend": "Trend je Jahrzehnt", "aenderung": "Änderung",
        "gefaehrdung": "Gefährdung (0-3)", "anfaelligkeit": "Anfälligkeit (0-2)", "punkte": "Punkte",
        "invest": "Investitionen (Finanzierung oder Förderung)", "schutz": "Absicherung",
        "massnahme": "Maßnahme", "kosten": "Kosten", "finanzierung": "Finanzierung / Hinweis",
        "tage": "Tage pro Jahr", "stern": "* statistisch gesichert (Mann-Kendall-Test, p < 0,05)",
        "gesprächspunkte": "Gesprächspunkte", "fragen": "Fragen, die die Bank stellen wird",
        "stufe": {"schwach": "Schwachstelle", "pruefen": "Zu prüfen", "schutz": "Geschützt"},
        "befragung_leer": "Es wurde keine Betriebsbefragung durchgeführt.",
        "keine": "Keine Angaben.",
    },
    1: {
        "titel": "Climate Risk Report", "unter": "Assessment of weather developments at the site",
        "firma": "Company", "standort": "Location", "taetigkeit": "Activity", "bereiche": "Areas",
        "datum": "Date", "daten": "Data basis", "seite": "Page", "von": "of",
        "s1": "1. Summary", "s2": "2. Measurements and development", "s3": "3. Risk assessment",
        "s4": "4. Result of the business interview", "s5": "5. Recommended actions",
        "s6": "6. Scenario: effect of the selected measures", "s7": "7. Preparing for the bank meeting",
        "s8": "8. Method, data sources and notes",
        "gefahr": "Hazard", "risiko": "Risk", "trend": "Trend per decade", "aenderung": "Change",
        "gefaehrdung": "Exposure (0-3)", "anfaelligkeit": "Vulnerability (0-2)", "punkte": "Points",
        "invest": "Investments (financing or funding)", "schutz": "Protection",
        "massnahme": "Measure", "kosten": "Cost", "finanzierung": "Financing / note",
        "tage": "Days per year", "stern": "* statistically significant (Mann-Kendall test, p < 0.05)",
        "gesprächspunkte": "Talking points", "fragen": "Questions the bank will ask",
        "stufe": {"schwach": "Weak point", "pruefen": "To be checked", "schutz": "Protected"},
        "befragung_leer": "No business interview was carried out.",
        "keine": "No information.",
    },
}


def sauber(text):
    """Nur Zeichen, die Helvetica (Windows-1252) darstellen kann."""
    text = str(text or "")
    for alt, neu in (("→", "to"), ("≥", ">="), ("≤", "<="), ("↑", ""), ("↓", ""), ("✓", ""),
                     (" ", " "), (" ", " "), ("\u2212", "-")):
        text = text.replace(alt, neu)
    text = re.sub(r"\*\*|__|`", "", text)               # Markdown-Reste (einzelnes * bleibt)
    return text.encode("cp1252", errors="ignore").decode("cp1252")


def esc(text):
    return sauber(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


STIL = {
    "text": ParagraphStyle("text", fontName="Helvetica", fontSize=9.5, leading=13.5, alignment=TA_LEFT),
    "klein": ParagraphStyle("klein", fontName="Helvetica", fontSize=8, leading=11, textColor=GRAU),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=TEAL,
                         spaceBefore=14, spaceAfter=6, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=colors.black,
                         spaceBefore=8, spaceAfter=3, keepWithNext=1),
    "titel": ParagraphStyle("titel", fontName="Helvetica-Bold", fontSize=24, leading=28, textColor=TEAL),
    "unter": ParagraphStyle("unter", fontName="Helvetica", fontSize=11, leading=15, textColor=GRAU),
    "firma": ParagraphStyle("firma", fontName="Helvetica-Bold", fontSize=15, leading=19),
    "zelle": ParagraphStyle("zelle", fontName="Helvetica", fontSize=8.5, leading=11),
    "zelleb": ParagraphStyle("zelleb", fontName="Helvetica-Bold", fontSize=8.5, leading=11,
                             textColor=colors.white),
    "punkt": ParagraphStyle("punkt", fontName="Helvetica", fontSize=9.5, leading=13.5, leftIndent=12,
                            bulletIndent=2),
}


def p(text, stil="text"):
    return Paragraph(esc(text), STIL[stil])


def punkte(liste, stil="punkt"):
    return [Paragraph(esc(t), STIL[stil], bulletText="•") for t in liste]


def logo(groesse=46):
    """Das Klimafee-Logo (Blatt mit Feenfluegeln) als Vektorgrafik."""
    d = Drawing(groesse, groesse)
    s = groesse / 120.0
    d.add(Circle(60 * s, 60 * s, 58 * s, fillColor=TEAL, strokeColor=None))
    for x, y, rx, ry, dunkel in ((38, 74, 21, 11, 0), (82, 74, 21, 11, 0), (42, 54, 15, 8, 1), (78, 54, 15, 8, 1)):
        d.add(Ellipse(x * s, y * s, rx * s, ry * s, fillColor=colors.Color(1, 1, 1, .85 - .25 * dunkel),
                      strokeColor=None))
    d.add(Polygon([60 * s, 86 * s, 74 * s, 70 * s, 76 * s, 50 * s, 60 * s, 18 * s, 44 * s, 50 * s, 46 * s, 70 * s],
                  fillColor=colors.HexColor("#d9f99d"), strokeColor=colors.white, strokeWidth=1.5))
    d.add(Rect(59 * s, 24 * s, 2.4 * s, 56 * s, fillColor=TEAL, strokeColor=None))
    return d


def balken(gefahren, beschriftung, einheit):
    """Vergleich frueher und aktuell je Gefahr, als Balkendiagramm."""
    breite, hoehe, rand = 170 * mm, 62 * mm, 6 * mm
    d = Drawing(breite, hoehe)
    hoechst = max([max(g["a_f"], g["b_f"]) for g in gefahren] + [1])
    spalte = (breite - 2 * rand) / max(len(gefahren), 1)
    unten, oben = 14 * mm, hoehe - 8 * mm
    d.add(Rect(rand, unten, breite - 2 * rand, 0.3, fillColor=LINIE, strokeColor=None))
    for i, g in enumerate(gefahren):
        x0 = rand + i * spalte + spalte * 0.18
        bw = spalte * 0.28
        for k, (wert, farbe) in enumerate(((g["a_f"], colors.HexColor("#9a9a9a")),
                                           (g["b_f"], HAZARD_FARBE[g["gefahr"]]))):
            h = (oben - unten - 8 * mm) * wert / hoechst
            x = x0 + k * (bw + 2 * mm)
            d.add(Rect(x, unten, bw, max(h, 0.5), fillColor=farbe, strokeColor=None))
            d.add(String(x + bw / 2, unten + h + 1.5 * mm, g["a_text" if k == 0 else "b_text"],
                         fontName="Helvetica-Bold", fontSize=8.5, textAnchor="middle"))
        d.add(String(rand + i * spalte + spalte / 2, unten - 5 * mm, sauber(g["name"]), fontName="Helvetica",
                     fontSize=8.5, textAnchor="middle"))
    # Legende
    d.add(Rect(rand, hoehe - 4.5 * mm, 3 * mm, 3 * mm, fillColor=colors.HexColor("#9a9a9a"), strokeColor=None))
    d.add(String(rand + 4.5 * mm, hoehe - 4 * mm, sauber(beschriftung[0]), fontName="Helvetica", fontSize=8))
    d.add(Rect(rand + 36 * mm, hoehe - 4.5 * mm, 3 * mm, 3 * mm, fillColor=TEAL, strokeColor=None))
    d.add(String(rand + 40.5 * mm, hoehe - 4 * mm, sauber(beschriftung[1]), fontName="Helvetica", fontSize=8))
    d.add(String(breite - rand, hoehe - 4 * mm, sauber(einheit), fontName="Helvetica", fontSize=8,
                 textAnchor="end", fillColor=GRAU))
    return d


def tabelle(kopf, zeilen, breiten, risiko_spalte=None, risiko_farben=None):
    daten = [[Paragraph(esc(k), STIL["zelleb"]) for k in kopf]]
    for r, z in enumerate(zeilen):
        zeile = []
        for c, text in enumerate(z):
            stil = STIL["zelle"]
            if risiko_spalte == c and risiko_farben:
                stil = ParagraphStyle("r", parent=STIL["zelle"], fontName="Helvetica-Bold",
                                      textColor=risiko_farben[r])
            zeile.append(Paragraph(esc(text), stil))
        daten.append(zeile)
    t = Table(daten, colWidths=breiten, repeatRows=1)
    stil = [("BACKGROUND", (0, 0), (-1, 0), TEAL), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, TEAL_HELL]),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINIE), ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 5)]
    t.setStyle(TableStyle(stil))
    return t


class NummerierteSeiten(canvas.Canvas):
    """Fusszeile 'Seite x von y' (zweiter Durchlauf fuer die Gesamtzahl)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._seiten = []

    def showPage(self):
        self._seiten.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n = len(self._seiten)
        for zustand in self._seiten:
            self.__dict__.update(zustand)
            self._fuss(n)
            super().showPage()
        super().save()

    def _fuss(self, n):
        self.setStrokeColor(LINIE); self.setLineWidth(0.5)
        self.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
        self.setFont("Helvetica", 8); self.setFillColor(GRAU)
        self.drawString(20 * mm, 10.5 * mm, sauber(self.kopfzeile))
        self.drawRightString(190 * mm, 10.5 * mm, f"{self.lab['seite']} {self._pageNumber} {self.lab['von']} {n}")


def erstelle(sprache_index, d):
    """PDF als Bytes. `d` siehe klimacheck.py (alle Texte schon in der gewaehlten Sprache)."""
    lab = L[sprache_index]
    puffer = io.BytesIO()
    doc = BaseDocTemplate(puffer, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm,
                          bottomMargin=22 * mm, title=sauber(f"{lab['titel']} - {d['firma']}"),
                          author="Klimafee", subject=sauber(lab["unter"]))
    doc.addPageTemplates([PageTemplate(id="seite", frames=[Frame(
        doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="rahmen", leftPadding=0, rightPadding=0,
        topPadding=0, bottomPadding=0)])])
    breite = doc.width
    inhalt = []

    # ---- Titelblock
    kopf = Table([[logo(), [Paragraph(esc(lab["titel"]).upper(), STIL["titel"]),
                            Paragraph(esc(lab["unter"]), STIL["unter"])]]],
                 colWidths=[18 * mm, breite - 18 * mm])
    kopf.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    inhalt += [kopf, Spacer(1, 4 * mm), Table([[""]], colWidths=[breite], rowHeights=[1.2],
                                             style=[("BACKGROUND", (0, 0), (-1, -1), TEAL)]),
               Spacer(1, 5 * mm), Paragraph(esc(d["firma"]), STIL["firma"]), Spacer(1, 3 * mm)]
    meta = [[lab["standort"], d["standort"]], [lab["taetigkeit"], d["taetigkeit"] or lab["keine"]],
            [lab["bereiche"], d["bereiche"]], [lab["daten"], d["datenquelle"]], [lab["datum"], d["datum"]]]
    mt = Table([[Paragraph(f"<b>{esc(a)}</b>", STIL["zelle"]), Paragraph(esc(b), STIL["zelle"])] for a, b in meta],
               colWidths=[32 * mm, breite - 32 * mm])
    mt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, LINIE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                            ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    inhalt.append(mt)

    # ---- 1. Zusammenfassung
    inhalt += [p(lab["s1"], "h1"), p(d["kernsatz"])]
    inhalt += [Spacer(1, 3 * mm), tabelle(
        [lab["gefahr"], lab["risiko"], d["zeitraum_a"], d["zeitraum_b"], lab["trend"]],
        [[g["name"], g["risiko"], g["a_text"], g["b_text"], g["trend"]] for g in d["gefahren"]],
        [38 * mm, 32 * mm, 30 * mm, 30 * mm, breite - 130 * mm], risiko_spalte=1,
        risiko_farben=[RISIKO[g["stufe"]] for g in d["gefahren"]])]

    # ---- 2. Messwerte
    inhalt += [p(lab["s2"], "h1"), p(d["zeitraum_text"]), Spacer(1, 3 * mm),
               balken(d["gefahren"], (d["zeitraum_a"], d["zeitraum_b"]), lab["tage"]),
               Spacer(1, 2 * mm), tabelle(
                   [lab["gefahr"], d["zeitraum_a"], d["zeitraum_b"], lab["aenderung"], lab["trend"]],
                   [[g["name"], g["a_text"], g["b_text"], g["aenderung"], g["trend"]] for g in d["gefahren"]],
                   [44 * mm, 30 * mm, 30 * mm, 28 * mm, breite - 132 * mm]),
               Spacer(1, 1.5 * mm), p(lab["stern"], "klein"), p(d["schwellen"], "klein")]

    # ---- 3. Risikobewertung
    inhalt += [p(lab["s3"], "h1"), p(d["risiko_regel"]), Spacer(1, 3 * mm), tabelle(
        [lab["gefahr"], lab["gefaehrdung"], lab["anfaelligkeit"], lab["punkte"], lab["risiko"]],
        [[g["name"], g["gefaehrdung"], g["anfaelligkeit"], g["punkte"], g["risiko"]] for g in d["gefahren"]],
        [44 * mm, 34 * mm, 34 * mm, 22 * mm, breite - 134 * mm], risiko_spalte=4,
        risiko_farben=[RISIKO[g["stufe"]] for g in d["gefahren"]])]

    # ---- 4. Befragung
    inhalt.append(p(lab["s4"], "h1"))
    if d["befunde"]:
        inhalt.append(tabelle([lab["gefahr"], lab["massnahme"].replace(lab["massnahme"], "Befund" if sprache_index == 0 else "Finding"),
                               "Status"],
                              [[g, text, lab["stufe"][status]] for status, g, text in d["befunde"]],
                              [30 * mm, breite - 60 * mm, 30 * mm]))
    else:
        inhalt.append(p(lab["befragung_leer"]))

    # ---- 5. Handlungsempfehlungen
    inhalt += [p(lab["s5"], "h1"), p(d["vorher"])]
    for titel, liste in ((lab["invest"], d["invest"]), (lab["schutz"], d["absichern"])):
        if liste:
            inhalt += [p(titel, "h2"), tabelle(
                [lab["massnahme"], lab["kosten"], lab["finanzierung"]],
                [[t, k or "-", h or "-"] for t, k, h in liste],
                [breite * 0.42, breite * 0.2, breite * 0.38])]

    # ---- 6. Szenario
    if d["szenario"]:
        inhalt += [p(lab["s6"], "h1")] + punkte(d["szenario"]) + [Spacer(1, 1 * mm), p(d["szenario_hinweis"], "klein")]

    # ---- 7. Bankgespraech
    inhalt += [p(lab["s7"], "h1"), p(lab["gesprächspunkte"], "h2")] + punkte(d["bankpunkte"])
    inhalt += [p(lab["fragen"], "h2")] + punkte(d["checkliste"])

    # ---- 8. Methodik
    inhalt += [p(lab["s8"], "h1"), p(d["methode"]), Spacer(1, 2 * mm), p(d["grenze"], "klein")]

    def seite(c, doc_):
        pass

    NummerierteSeiten.kopfzeile = f"Klimafee  |  {lab['titel']}  |  {d['firma']}"
    NummerierteSeiten.lab = lab
    doc.build(inhalt, canvasmaker=NummerierteSeiten)
    return puffer.getvalue()
