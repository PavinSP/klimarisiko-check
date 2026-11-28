"""Tests ohne Netz:  python -m unittest"""

import unittest

import numpy as np

import hyras


class Raster(unittest.TestCase):
    def test_zelle_schweinfurt(self):
        # Zeile/Spalte aus den lat/lon-Feldern der HYRAS-Datei
        self.assertEqual(hyras.zelle(50.0536206, 10.2303712), (319, 316))

    def test_ausserhalb(self):
        with self.assertRaises(ValueError):
            hyras.zelle(40.0, -3.0)


class Kennzahlen(unittest.TestCase):
    def test_temperatur_schwellen(self):
        tx = np.array([29.9, 30.0, 31.0, 32.0, 25.0, -0.1, 20.0])[:, None]
        k = hyras.kennzahlen_aus_tagen("tasmax", tx)
        self.assertEqual((k["hitzetage"][0], k["sommertage"][0], k["eistage"][0]), (3, 5, 1))
        self.assertEqual(k["hitzewellentage"][0], 3)     # 30, 31, 32 in Folge

    def test_keine_hitzewelle_bei_zwei_tagen(self):
        tx = np.array([31.0, 31.0, 20.0, 31.0, 31.0])[:, None]
        self.assertEqual(hyras.kennzahlen_aus_tagen("tasmax", tx)["hitzewellentage"][0], 0)

    def test_regen_und_luecken(self):
        pr = np.array([[19.9, np.nan], [20.0, np.nan], [35.5, np.nan]])
        k = hyras.kennzahlen_aus_tagen("pr", pr)
        self.assertEqual((k["starkregentage"][0], k["extremregentage"][0]), (2, 1))
        self.assertEqual(k["max_tagesregen_mm"][0], 35.5)
        self.assertTrue(np.isnan(k["max_tagesregen_mm"][1]))


class Ort(unittest.TestCase):
    def test_plz_und_name(self):
        self.assertEqual(hyras.finde_ort("97421")["ort"], "Schweinfurt")
        self.assertEqual(hyras.finde_ort("aschaffenburg")["plz"][:2], "63")
        with self.assertRaises(ValueError):
            hyras.finde_ort("00000")


if __name__ == "__main__":
    unittest.main()
