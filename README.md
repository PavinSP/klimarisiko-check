# Klimarisiko-Check für den Standort

Hackathon "KI für nachhaltige Entwicklung" (Würzburg, 28.11.2026), Hyko-Thema 6.

Eine kleine Streamlit-App: Firma suchen, Betrieb frei beschreiben, dann zeigt sie
anhand von DWD-Stationsdaten, wie sich Hitze-, Frost- und Starkregentage über die
Jahrzehnte verändert haben, und schlägt 3 Maßnahmen vor.

## Start

```
pip install -r requirements.txt
streamlit run klimacheck.py
```

Online-Demo: Streamlit Community Cloud, aktualisiert sich bei jedem Push auf `main`.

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

## Sprache (optional)

- **Erzählen statt tippen:** Aufnahme in der App. Erkennung lokal mit
  [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (`whisper-cli` und ein Modell,
  Pfad in `WHISPER_MODEL`), sonst über ElevenLabs mit `ELEVENLABS_API_KEY`.
- **Erklären lassen:** Ein ElevenLabs-Agent erklärt Ergebnis, Maßnahmen und das
  Bankgespräch. Einrichtung: [docs/elevenlabs-agent.md](docs/elevenlabs-agent.md).

Schlüssel gehören in `.streamlit/secrets.toml` (wird nicht eingecheckt).

## Wie es funktioniert

1. Firma oder Adresse tippen, Vorschlag wählen (OpenStreetMap: Photon, Nominatim)
2. Website lesen, Tätigkeit zusammenfassen; Text und Bereiche sind frei änderbar
3. Nächstgelegene DWD-Station mit langer, aktueller Messreihe wählen
4. Tageswerte laden (historical + recent, Duplikate entfernen)
5. Pro Jahr zählen: Hitzetage (TXK ≥ 30 °C), Frosttage (TNK < 0 °C), Starkregentage (RSK ≥ 20 mm)
6. Unvollständige Jahre ausschließen, zwei Zeiträume vergleichen
7. Eine Maßnahme je Gefahr (Regeln, auf Wunsch KI), Kurzbericht als Download
8. Anzeige auf Deutsch oder Englisch

Die Zahlen kommen immer aus dem Code, nie von der KI.

## Datenschutz

Der Suchtext geht an die OpenStreetMap-Dienste, die Website der Firma wird direkt
abgerufen. Die KI läuft lokal. Startet man den Sprachassistenten, gehen Stimme und Auswertung
an ElevenLabs.

## Hinweis

Auswertung vergangener Messwerte der nächsten Station. Keine Klimaprognose und
kein Hochwasser- oder Standortgutachten.

Datenquellen: Deutscher Wetterdienst (DWD), Open Data; © OpenStreetMap-Mitwirkende.
