"""
Sprache.

- Spracheingabe: Betrieb muendlich beschreiben. Lokal mit whisper.cpp, falls vorhanden,
  sonst mit ElevenLabs (ELEVENLABS_API_KEY).
- Sprachassistent: ein ElevenLabs-Agent erklaert die Auswertung (ELEVENLABS_AGENT_ID).
  Einrichtung: docs/elevenlabs-agent.md
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import requests
import streamlit as st

import figuren

SDK = "https://cdn.jsdelivr.net/npm/@elevenlabs/client@1.38.0/+esm"


def einstellung(name):
    """Aus der Umgebung oder aus .streamlit/secrets.toml, sonst leer."""
    if os.environ.get(name):
        return os.environ[name]
    try:
        return str(st.secrets.get(name, ""))
    except Exception:                       # keine secrets.toml vorhanden
        return ""


# ----------------------------------------------------------------------
# Spracheingabe
# ----------------------------------------------------------------------
def _whisper():
    """(Programm, Modell) fuer die lokale Erkennung oder None."""
    programm = shutil.which("whisper-cli")
    ordner = Path.home() / ".voicemode/services/whisper/models"
    modelle = [os.environ.get("WHISPER_MODEL"), ordner / "ggml-large-v3-turbo.bin",
               ordner / "ggml-base.bin"]
    modell = next((str(m) for m in modelle if m and Path(m).is_file()), None)
    return (programm, modell) if programm and modell else None


def eingabe_moeglich():
    return bool(_whisper() or einstellung("ELEVENLABS_API_KEY"))


def erkennung_lokal():
    return _whisper() is not None


def _lokal(wav):
    programm, modell = _whisper()
    with tempfile.TemporaryDirectory() as ordner:
        datei = Path(ordner) / "aufnahme.wav"
        datei.write_bytes(wav)
        lauf = subprocess.run([programm, "-m", modell, "-f", str(datei), "-l", "auto", "-nt", "-np"],
                              capture_output=True, timeout=180, check=True)
    return lauf.stdout.decode("utf-8", errors="replace")


def _elevenlabs(wav, schluessel):
    antwort = requests.post(
        "https://api.elevenlabs.io/v1/speech-to-text", headers={"xi-api-key": schluessel},
        data={"model_id": "scribe_v2", "tag_audio_events": "false"},
        files={"file": ("aufnahme.wav", wav, "audio/wav")}, timeout=90)
    antwort.raise_for_status()
    return antwort.json()["text"]


@st.cache_data(ttl=600, show_spinner=False)
def transkribiere(wav):
    """Erkannter Text, "" wenn nichts verstanden wurde, None bei einem Fehler."""
    try:
        if _whisper():
            text = _lokal(wav)
        else:
            text = _elevenlabs(wav, einstellung("ELEVENLABS_API_KEY"))
    except Exception:
        return None
    text = re.sub(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*", " ", text)     # [Musik], (Rauschen) usw.
    return " ".join(text.split())


# ----------------------------------------------------------------------
# Sprachassistent (ElevenLabs-Agent)
# ----------------------------------------------------------------------
_HTML = """<div class="stimme"><button type="button"></button>
<span class="status" role="status"></span><div class="verlauf"></div></div>"""

_CSS = """
.stimme { font-family: var(--st-font); color: var(--st-text-color); display: flex; flex-direction: column;
          align-items: flex-end; gap: 6px; }
button { background: linear-gradient(90deg, #0f766e, #0e9f6e); color: #fff; border: 0; border-radius: 999px;
         padding: 14px 22px; font: 600 15px var(--st-font); cursor: pointer;
         box-shadow: 0 10px 26px rgba(15,118,110,.35); transition: transform .15s ease, box-shadow .15s ease; }
button:hover { transform: translateY(-2px); box-shadow: 0 14px 30px rgba(15,118,110,.42); }
button:disabled { opacity: .6; cursor: wait; }
.status { font-size: 13px; opacity: .8; background: rgba(255,255,255,.9); border-radius: 999px; padding: 2px 10px; }
.status:empty { display: none; }
.verlauf { max-height: 200px; width: 300px; overflow-y: auto; background: rgba(255,255,255,.95);
           border-radius: 14px; box-shadow: 0 8px 24px rgba(0,0,0,.12); padding: 4px 12px; font-size: 14px; }
.verlauf:empty { display: none; }
.verlauf p { margin: 6px 0; }
/* Mit Figur: waehrend des Gespraechs spricht nur die Figur (Sprechblase), kein zweites Fenster */
.stimme.mitfigur.aktiv { display: none; }
"""

_JS = figuren.JS + """
export default function ({ data, parentElement, setTriggerValue }) {
  const knopf = parentElement.querySelector("button");
  const status = parentElement.querySelector(".status");
  const verlauf = parentElement.querySelector(".verlauf");
  // Der Zustand haengt am Element, damit ein Gespraech Neuberechnungen der Seite uebersteht.
  const z = (parentElement.__stimme ??= { gespraech: null, verbindet: false });
  const T = data.texte;
  const wurzel = parentElement.querySelector(".stimme");
  const zeige = () => {
    knopf.textContent = z.gespraech ? T.ende : T.start;
    knopf.disabled = z.verbindet;
    wurzel.classList.toggle("mitfigur", !!data.figur);
    wurzel.classList.toggle("aktiv", !!(z.gespraech || z.verbindet));
  };

  knopf.onclick = async () => {
    if (z.gespraech) { await z.gespraech.endSession(); return; }
    z.verbindet = true; zeige();
    status.textContent = T.verbinde; verlauf.replaceChildren();
    let beendet = false;
    // Die Figur erscheint, solange das Gespraech laeuft
    z.figur?.weg(true);
    const figur = (z.figur = data.figur && schwebendeFigur({
      svg: data.figur.svg, name: data.figur.name, endeText: T.ende,
      ende: () => z.gespraech?.endSession(),
    }));
    figur?.zustand("verbinde"); figur?.sage("…");
    try {
      try {
        const probe = await navigator.mediaDevices.getUserMedia({ audio: true });
        probe.getTracks().forEach((t) => t.stop());
      } catch { status.textContent = T.mikrofon; figur?.weg(); return; }

      const { Conversation } = await import(data.sdk);
      const optionen = {
        agentId: data.agent,
        dynamicVariables: data.variablen,
        onConnect: () => { status.textContent = T.hoert; figur?.zustand("hoert"); figur?.sage(""); },
        onModeChange: ({ mode }) => {
          status.textContent = mode === "speaking" ? T.spricht : T.hoert;
          figur?.zustand(mode === "speaking" ? "spricht" : "hoert");
        },
        onMessage: ({ message, role, source }) => {
          const vomNutzer = (role || source) === "user";
          // Im Interview zaehlt die gesprochene Antwort wie eine getippte
          if (vomNutzer && z.daten?.interview && message?.trim()) z.senden?.("antwort", message.trim());
          if (!vomNutzer) figur?.sage(message);          // Untertitel in der Sprechblase
          const zeile = document.createElement("p");
          zeile.textContent = (vomNutzer ? "🗣️ " : "🤖 ") + message;
          verlauf.append(zeile); verlauf.scrollTop = verlauf.scrollHeight;
        },
        onDisconnect: (d) => {
          beendet = true; z.gespraech = null; figur?.weg();
          if (z.daten?.interview) z.senden?.("ende", Date.now());    // App blendet das Gespraech aus
          status.textContent = d?.reason === "error" ? `${T.fehler} ${d.message}` : T.beendet;
          zeige();
        },
        onError: (m) => { status.textContent = `${T.fehler} ${m}`; },
      };
      const overrides = {};
      if (data.sprache) overrides.agent = { language: data.sprache };
      if (data.stimme) overrides.tts = { voiceId: data.stimme };
      if (Object.keys(overrides).length) optionen.overrides = overrides;
      const gespraech = await Conversation.startSession(optionen);
      figur?.lautstaerke(() => ({ aus: gespraech.getOutputVolume?.() ?? 0,
                                  ein: gespraech.getInputVolume?.() ?? 0 }));
      if (!parentElement.isConnected) await gespraech.endSession();
      else if (!beendet) {
        z.gespraech = gespraech;
        if (z.daten?.kontext) { gespraech.sendContextualUpdate?.(z.daten.kontext); z.kontext = z.daten.kontext; }
      }
    } catch (e) {
      status.textContent = `${T.fehler} ${e?.message ?? e?.reason ?? e}`;
      figur?.weg();
    } finally {
      z.verbindet = false; zeige();
    }
  };
  zeige();

  // Seite gewechselt oder neue Daten: dem laufenden Gespraech mitteilen, was jetzt zu sehen ist
  z.daten = data;
  z.senden = setTriggerValue;
  if (z.gespraech && data.kontext && data.kontext !== z.kontext) {
    try { z.gespraech.sendContextualUpdate?.(data.kontext); z.kontext = data.kontext; } catch {}
  }

  // Nur auflegen, wenn das Element wirklich von der Seite verschwunden ist.
  return () => setTimeout(() => {
    if (parentElement.isConnected) return;
    if (z.gespraech) z.gespraech.endSession(); else z.figur?.weg(true);
  }, 300);
}
"""

_assistent = st.components.v2.component("klima_sprachassistent", html=_HTML, css=_CSS, js=_JS)


def assistent(agent, variablen, texte, sprache, key, kontext="", bei_antwort=None, bei_ende=None):
    """Knopf zum Starten und Beenden des Gespraechs mit dem Agenten.

    kontext: was gerade auf der Seite steht (und was die Firmen-Website sagt). Wird beim
    Start und bei jeder Aenderung als 'contextual update' an das laufende Gespraech gesendet.
    """
    erlaubt = einstellung("ELEVENLABS_ALLOW_OVERRIDES").lower() == "true"
    stimme_id = einstellung(f"ELEVENLABS_VOICE_{sprache.upper()}") if erlaubt else ""
    gewaehlt = figuren.figur(einstellung("KLIMA_FIGUR"))
    _assistent(key=key, data={"agent": agent, "variablen": variablen, "texte": texte, "sdk": SDK,
                              "sprache": sprache if erlaubt else None, "stimme": stimme_id or None,
                              "figur": {"svg": gewaehlt["svg"], "name": gewaehlt["name"]},
                              "kontext": kontext, "interview": bool(bei_antwort)},
               **({"on_antwort_change": bei_antwort} if bei_antwort else {}),
               **({"on_ende_change": bei_ende} if bei_ende else {}))
