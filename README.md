# Klimarisiko-Check für den Standort

Hackathon "KI für nachhaltige Entwicklung" (Würzburg, 28.11.2026), Hyko-Thema 6.

Eine kleine Streamlit-App: Standort und Betriebsart wählen, dann zeigt sie anhand
von DWD-Stationsdaten, wie sich Hitze-, Frost- und Starkregentage über die
Jahrzehnte verändert haben, und schlägt 3 Maßnahmen vor.

## Start

```
pip install -r requirements.txt
streamlit run klimacheck.py
```

Online-Demo: Streamlit Community Cloud, aktualisiert sich bei jedem Push auf `main`.

## Wie es funktioniert

1. Nächstgelegene DWD-Station mit langer, aktueller Messreihe wählen
2. Tageswerte laden (historical + recent, Duplikate entfernen)
3. Pro Jahr zählen: Hitzetage (TXK ≥ 30 °C), Frosttage (TNK < 0 °C), Starkregentage (RSK ≥ 20 mm)
4. Unvollständige Jahre ausschließen, zwei Zeiträume vergleichen
5. Eine regelbasierte Maßnahme je Gefahr und Betriebsart, Kurzbericht als Download
6. Anzeige auf Deutsch oder Englisch: Karten, Maßnahmen, Verlauf je Jahr

## Hinweis

Auswertung vergangener Messwerte der nächsten Station. Keine Klimaprognose und
kein Hochwasser- oder Standortgutachten.

Datenquelle: Deutscher Wetterdienst (DWD), Open Data.
