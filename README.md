<img src="assets/logo.svg" alt="Klimafee-Logo" width="96" align="right">

# Klimafee – Die Klimafee für kleine Betriebe

Hackathon "KI für nachhaltige Entwicklung" (Würzburg, 28.11.2026), Hyko-Thema 6 („Klimarisiko-Check für den Standort“).

Eine kleine Streamlit-App: Firma suchen, Betrieb frei beschreiben, dann zeigt sie
anhand von DWD-Stationsdaten, wie sich Hitze-, Frost- und Starkregentage über die
Jahrzehnte verändert haben, bewertet das Risiko für den Betrieb und schlägt
Maßnahmen vor.

## Start

```
pip install -r requirements.txt
streamlit run klimacheck.py
```

Online-Demo: Streamlit Community Cloud, aktualisiert sich bei jedem Push auf `main`.

Tests (ohne Netz): `python -m unittest`
Nur Klimadaten als JSON: `python klimadaten.py 49.7913 9.9534`

## Lokale KI (optional)

Mit [Ollama](https://ollama.com) und einem dieser Modelle fasst die App die Website
der Firma zusammen und schneidet die Maßnahmen auf den Betrieb zu:
`qwen3:14b`, `qwen2.5:14b` oder `gemma3:12b`.

```
ollama pull qwen3:14b
ollama serve          # entfällt, wenn die Ollama-App läuft
```

Ohne KI läuft alles andere: Beschreibung von der Website oder selbst eingeben,
Bereiche per Stichwort, Standard-Maßnahmen. Das gilt auch für die
Online-Demo: Dort gibt es kein Ollama.

## Was wäre, wenn?

Unter den Maßnahmen: Kosten pro betroffenem Tag schätzen, Maßnahmen anhaken, Investition,
Ersparnis, Amortisation und Minderung sehen (`simulator.py`). Tage aus den DWD-Daten, Kosten
und Wirkungen sind änderbare Beispielwerte. Das Szenario geht in die Bankpunkte und den Bericht.

## Sprache (optional)

- **Erzählen statt tippen:** Aufnahme in der App. Erkennung lokal mit
  [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (`whisper-cli` und ein Modell,
  Pfad in `WHISPER_MODEL`), sonst über ElevenLabs mit `ELEVENLABS_API_KEY`.
- **Erklären lassen:** Ein ElevenLabs-Agent erklärt Ergebnis, Maßnahmen und das
  Bankgespräch. Einrichtung: [docs/elevenlabs-agent.md](docs/elevenlabs-agent.md).
- **Figur:** Während des Gesprächs schwebt eine animierte Figur über der Seite.
  Auswahl mit `KLIMA_FIGUR`, Vorschau: `streamlit run figuren_vorschau.py`.

Schlüssel gehören in `.streamlit/secrets.toml` (wird nicht eingecheckt).

## Wie es funktioniert

1. Firma oder Adresse tippen, Vorschlag wählen (OpenStreetMap: Photon, Nominatim)
2. Website lesen, Tätigkeit zusammenfassen; Text und Bereiche sind frei änderbar
3. Nächstgelegene aktive DWD-Station mit Daten seit 1961 wählen; hat sie zu große
   Lücken, die nächste versuchen (`klimadaten.py`, Download-Cache in `data_cache/`)
4. Tageswerte laden (historical + recent, Duplikate entfernen)
5. Pro Jahr zählen: Hitzetage (TXK ≥ 30 °C), Frosttage (TNK < 0 °C), Starkregentage (RSK ≥ 20 mm);
   das laufende Jahr und Jahre mit weniger als 350 Messtagen auslassen
6. Zwei Zeiträume vergleichen, Trend mit Sen-Steigung und Mann-Kendall-Test
7. Risiko je Gefahr (`risiko.py`) = Gefährdung am Standort (0–3) + Anfälligkeit des
   Betriebs (0–2, bei mehreren Bereichen der höchste Wert): 0–1 gering, 2–3 mittel, 4–5 hoch
8. Maßnahmen nach Risiko sortiert (Regeln, auf Wunsch KI), Kurzbericht als Download
9. Anzeige auf Deutsch oder Englisch

Die Zahlen kommen immer aus dem Code, nie von der KI.

## Datenschutz

Der Suchtext geht an die OpenStreetMap-Dienste, die Website der Firma wird direkt
abgerufen. Die KI läuft lokal. Startet man den Sprachassistenten, gehen Stimme und Auswertung
an ElevenLabs.

## Hinweis

Auswertung vergangener Messwerte der nächsten Station. Keine Klimaprognose und
kein Hochwasser- oder Standortgutachten. Kurze Starkregen sind in Tageswerten
nicht sichtbar. Stationsverlegungen können Zeitreihen beeinflussen.

Datenquellen: Deutscher Wetterdienst (DWD), Open Data; © OpenStreetMap-Mitwirkende.
