"""
Vorschau aller Figuren fuer den Sprachassistenten (ohne ElevenLabs, kostet nichts).

    streamlit run figuren_vorschau.py --server.port 8503
"""

import streamlit as st

import figuren

st.set_page_config(page_title="Figur auswählen", page_icon="🎭", layout="wide")
st.title("🎭 Pick the voice assistant's character")
st.markdown("Each character floats over the app while a conversation is running. Try the "
            "states below, or **Float** to see it on top of the page. The mouth follows the "
            "voice volume (simulated here). Default: **Erdi**. Change it in `.streamlit/secrets.toml` as "
            '`KLIMA_FIGUR = "<key>"`.')

_HTML = '<div class="galerie"></div>'
_CSS = figuren.CSS + """
.galerie { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 18px;
           font-family: var(--st-font); color: var(--st-text-color); }
.karte { border: 1px solid rgba(128,128,128,.3); border-radius: 14px; padding: 16px; text-align: center; }
.karte .figur { width: 150px; margin: 6px auto 10px; }
.karte h3 { margin: 4px 0 0; font-size: 20px; }
.karte p { margin: 2px 0 10px; opacity: .7; font-size: 14px; }
.karte code { font-size: 13px; }
.knoepfe { display: flex; flex-wrap: wrap; gap: 6px; justify-content: center; margin-top: 10px; }
.knoepfe button { border: 1px solid rgba(128,128,128,.4); background: transparent; color: inherit;
                  border-radius: 8px; padding: 6px 10px; font: 14px var(--st-font); cursor: pointer; }
.knoepfe button[aria-pressed="true"] { background: var(--st-primary-color); color: #fff; border-color: transparent; }
"""
_JS = figuren.JS + """
export default function ({ data, parentElement }) {
  const galerie = parentElement.querySelector(".galerie");
  galerie.replaceChildren();
  const t0 = performance.now();
  // Erfundene Lautstaerke, die nach Sprache klingt
  const sprechen = () => { const t = (performance.now() - t0) / 1000;
    return Math.abs(Math.sin(t * 11)) * (0.12 + 0.2 * Math.abs(Math.sin(t * 2.3))); };
  const zuhoeren = () => { const t = (performance.now() - t0) / 1000;
    return 0.08 + 0.08 * Math.abs(Math.sin(t * 5)); };
  const stopps = [];
  for (const f of data.figuren) {
    const karte = document.createElement("div"); karte.className = "karte";
    const fig = figurElement(f.svg, f.name);
    stopps.push(belebe(fig, () => ({ aus: sprechen(), ein: zuhoeren() })));
    const titel = document.createElement("h3"); titel.textContent = f.name;
    const art = document.createElement("p"); art.textContent = f.art;
    const schluessel = document.createElement("code"); schluessel.textContent = `KLIMA_FIGUR = "${f.id}"`;
    const knoepfe = document.createElement("div"); knoepfe.className = "knoepfe";
    const zustaende = [["ruhe", "Idle"], ["verbinde", "Connecting"], ["hoert", "Listening"], ["spricht", "Speaking"]];
    const alle = zustaende.map(([z, text]) => {
      const b = document.createElement("button"); b.type = "button"; b.textContent = text;
      b.setAttribute("aria-pressed", String(z === "ruhe"));
      b.onclick = () => { fig.dataset.zustand = z; alle.forEach((x) => x.setAttribute("aria-pressed", String(x === b))); };
      return b;
    });
    const schweben = document.createElement("button"); schweben.type = "button"; schweben.textContent = "Float ↗";
    schweben.onclick = () => zeigeSchwebend(f);
    knoepfe.append(...alle, schweben);
    karte.append(fig, titel, art, schluessel, knoepfe);
    galerie.append(karte);
  }

  // Ein kleines Demo-Gespraech mit der schwebenden Figur
  function zeigeSchwebend(f) {
    let aus = true, timer;
    const s = schwebendeFigur({ svg: f.svg, name: f.name, endeText: "End",
                                ende: () => { aus = false; clearTimeout(timer); s.weg(); } });
    s.lautstaerke(() => ({ aus: sprechen(), ein: zuhoeren() }));
    const ablauf = [["verbinde", "…", 1500],
      ["spricht", "Hallo! Ich bin die Klimafee. Soll ich Ihnen Ihren Klimacheck erklären?", 3500],
      ["hoert", "", 2500],
      ["spricht", "Gern. Am stärksten zugenommen haben bei Ihnen die Hitzetage.", 4000],
      ["hoert", "", 3000]];
    let i = 0;
    const weiter = () => { if (!aus) return; const [z, text, ms] = ablauf[i % ablauf.length]; i++;
      s.zustand(z); s.sage(text); timer = setTimeout(weiter, ms); };
    weiter();
  }
  return () => stopps.forEach((h) => h());
}
"""
_galerie = st.components.v2.component("figuren_galerie", html=_HTML, css=_CSS, js=_JS)
_galerie(key="galerie", data={"figuren": [
    {"id": k, "name": f["name"], "art": f["art"], "svg": f["svg"]} for k, f in figuren.FIGUREN.items()]})
