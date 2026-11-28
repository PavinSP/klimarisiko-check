"""Tests fuer simulator.py (ohne Netz):  python -m unittest"""

import unittest

import handlungsplan as hp
import simulator as sim


class Rechnung(unittest.TestCase):
    def test_ohne_massnahmen(self):
        e = sim.simuliere({"hitze": 8000, "regen": 4500, "frost": 0}, [])
        self.assertEqual(e["vorher"], 12500)
        self.assertEqual(e["nachher"], 12500)
        self.assertEqual(e["ersparnis"], 0)
        self.assertIsNone(e["amortisation_monate"])
        self.assertEqual(e["minderung"], 0)

    def test_eine_massnahme(self):
        e = sim.simuliere({"hitze": 8000, "regen": 4000},
                          [{"gefahr": "hitze", "kosten": 2000, "wirkung": .25}])
        self.assertAlmostEqual(e["ersparnis"], 2000)
        self.assertAlmostEqual(e["amortisation_monate"], 12)
        self.assertAlmostEqual(e["rest"]["regen"], 4000)      # andere Gefahr unberuehrt

    def test_zwei_auf_dieselbe_gefahr_multiplizieren(self):
        # Beispiel aus der Aufgabe: 15.000 € -> 9.563 €, 6,6 Monate
        e = sim.simuliere({"hitze": 15000}, [
            {"gefahr": "hitze", "kosten": 2500, "wirkung": .25},
            {"gefahr": "hitze", "kosten": 500, "wirkung": .15}])
        self.assertAlmostEqual(e["nachher"], 9562.5)
        self.assertAlmostEqual(e["investition"], 3000)
        self.assertAlmostEqual(e["amortisation_monate"], 6.62, places=2)
        self.assertAlmostEqual(e["minderung"], .3625)

    def test_volle_wirkung_und_grenzen(self):
        e = sim.simuliere({"regen": 1000}, [
            {"gefahr": "regen", "kosten": 100, "wirkung": 1.0},
            {"gefahr": "regen", "kosten": 100, "wirkung": 1.7}])   # ueber 100 % wird gekappt
        self.assertEqual(e["nachher"], 0)
        self.assertEqual(e["minderung"], 1)

    def test_keine_ersparnis_ohne_belastung(self):
        e = sim.simuliere({"frost": 0}, [{"gefahr": "frost", "kosten": 400, "wirkung": .3}])
        self.assertIsNone(e["amortisation_monate"])
        self.assertEqual(e["investition"], 400)


class Daten(unittest.TestCase):
    def test_jede_mindernde_massnahme_hat_werte(self):
        fehlen = [x["de"] for liste in [hp.ALLE, *hp.KATALOG.values()] for x in liste
                  if x["stufe"] in ("selbst", "bank") and x["gefahr"] in sim.GEFAHREN
                  and x["de"] not in sim.WERTE]
        self.assertEqual(fehlen, [])

    def test_tageskosten_folgen_anfaelligkeit(self):
        k = sim.tageskosten(["Werkhalle"])
        self.assertEqual(k["frost"], 0)                       # Werkhalle: Frost kaum betroffen
        self.assertEqual(k["hitze"], 2 * sim.TAGESKOSTEN["hitze"])

    def test_keine_versicherungen(self):
        stufen = hp.plan(["Werkhalle"], ["hitze", "regen", "frost"],
                         {g: ["Werkhalle"] for g in sim.GEFAHREN})
        self.assertTrue(all(x["stufe"] != "absichern" for x in sim.kandidaten(stufen)))

    def test_kostenlos_rechnet_sich_sofort(self):
        e = sim.simuliere({"regen": 4000}, [{"gefahr": "regen", "kosten": 0, "wirkung": .15}])
        self.assertEqual(e["amortisation_monate"], 0)
        self.assertEqual(sim.dauer(0, sim.TEXTE["Deutsch"], "Deutsch"), "sofort")
        self.assertEqual(sim.dauer(None, sim.TEXTE["English"], "English"), "–")
        self.assertEqual(sim.dauer(30, sim.TEXTE["Deutsch"], "Deutsch"), "2,5 Jahren")

    def test_euro_format(self):
        self.assertEqual(sim.euro(15000, "Deutsch"), "15.000 €")
        self.assertEqual(sim.euro(15000, "English"), "€15,000")


if __name__ == "__main__":
    unittest.main()
