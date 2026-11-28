"""Tests ohne Netz:  python -m unittest"""

import unittest

import risiko


def kennzahlen(hitze, regen, frost, trend_hitze=0.0, trend_frost=0.0, sig=True):
    def k(aktuell, t):
        return {"aktuell": aktuell, "trend": {"pro_jahrzehnt": t, "signifikant": sig and t != 0}}
    return {"hitzetage": k(hitze, trend_hitze), "starkregentage": k(regen, 0.0),
            "frosttage": k(frost, trend_frost)}


def nach_gefahr(bewertungen):
    return {b["gefahr"]: b for b in bewertungen}


class Bewertung(unittest.TestCase):
    def test_wuerzburg_werkhalle(self):
        b = nach_gefahr(risiko.bewerte(kennzahlen(15.9, 2.7, 69.2, 2.3, -4.7), "Werkhalle"))
        self.assertEqual(b["hitze"]["bewertung"], "hoch")       # 2 + 1 Trend + 2 Anfaelligkeit
        self.assertEqual(b["regen"]["bewertung"], "mittel")     # 1 + 1
        self.assertEqual(b["frost"]["bewertung"], "niedrig")    # 1 - 1 Trend + 0

    def test_nicht_signifikant_zaehlt_nicht(self):
        b = nach_gefahr(risiko.bewerte(kennzahlen(5, 1, 50, trend_hitze=3.0, sig=False), "Werkhalle"))
        self.assertEqual((b["hitze"]["gefaehrdung"], b["hitze"]["richtung"]), (0, 0))

    def test_ohne_trend(self):
        k = kennzahlen(20, 1, 50)
        k["hitzetage"]["trend"] = None                           # zu wenige Jahre
        self.assertEqual(nach_gefahr(risiko.bewerte(k, "Fuhrpark"))["hitze"]["gefaehrdung"], 2)

    def test_mehrere_bereiche_hoechste_anfaelligkeit(self):
        k = kennzahlen(15.9, 2.7, 69.2, 2.3, -4.7)
        b = nach_gefahr(risiko.bewerte(k, ["Werkhalle", "Fuhrpark"]))
        self.assertEqual(b["hitze"]["anfaelligkeit"], 2)        # Werkhalle
        self.assertEqual(b["frost"]["anfaelligkeit"], 2)        # Fuhrpark
        with self.assertRaises(ValueError):
            risiko.bewerte(k, [])

    def test_sortiert(self):
        for betrieb in risiko.ANFAELLIGKEIT:
            b = risiko.bewerte(kennzahlen(20, 5, 100, 2.0), betrieb)
            self.assertEqual([x["punkte"] for x in b], sorted((x["punkte"] for x in b), reverse=True))
            self.assertEqual({x["gefahr"] for x in b}, set(risiko.GEFAHREN))


if __name__ == "__main__":
    unittest.main()
