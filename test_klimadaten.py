"""Tests ohne Netz:  python -m unittest"""

import unittest

import numpy as np
import pandas as pd

import klimadaten as k


def tage(start, ende, txk=20.0, tnk=5.0, rsk=0.0):
    return pd.DataFrame({"datum": pd.date_range(start, ende), "TXK": txk, "TNK": tnk, "RSK": rsk})


class Jahreswerte(unittest.TestCase):
    def test_schwellen(self):
        df = tage("2000-01-01", "2000-12-31")
        df.loc[:2, "TXK"] = [29.9, 30.0, 35.0]
        df.loc[:2, "TNK"] = [-0.1, 0.0, -5.0]
        df.loc[:2, "RSK"] = [19.9, 20.0, 41.5]
        w = k.jahreswerte(df).loc[2000]
        self.assertEqual(list(w), [2, 2, 2, 41.5])

    def test_laufendes_jahr_zaehlt_nicht(self):
        w = k.jahreswerte(tage("2000-01-01", "2001-12-27"))
        self.assertEqual(list(w.index), [2000])

    def test_luecke_betrifft_nur_die_kennzahl(self):
        df = tage("2000-01-01", "2000-12-31")
        df.loc[:30, "RSK"] = np.nan
        w = k.jahreswerte(df).loc[2000]
        self.assertTrue(np.isnan(w["starkregentage"]))
        self.assertEqual(w["hitzetage"], 0)


class Trend(unittest.TestCase):
    def test_steigend(self):
        t = k.trend(pd.Series(np.arange(40) * 0.5, index=range(1980, 2020)))
        self.assertEqual(t["pro_jahrzehnt"], 5.0)
        self.assertTrue(t["signifikant"])

    def test_konstant(self):
        t = k.trend(pd.Series(3.0, index=range(1980, 2020)))
        self.assertEqual(t["pro_jahrzehnt"], 0.0)
        self.assertFalse(t["signifikant"])


class Stationen(unittest.TestCase):
    def test_zeile_mit_abgabe_spalte(self):
        zeile = ("05705 19470101 20261127            268     49.7704    9.9576 "
                 "Würzburg                                 Bayern                 Frei   ")
        s = k.lies_stationen(zeile).iloc[0]
        self.assertEqual((s["name"], s["land"]), ("Würzburg", "Bayern"))


if __name__ == "__main__":
    unittest.main()
