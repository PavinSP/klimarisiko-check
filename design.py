"""
Aussehen der App: Klima-Thema, Startseite, Schrittanzeige und Waermestreifen.

Nur Darstellung, keine Logik. Alle Animationen entfallen bei
'prefers-reduced-motion' (Betriebssystem-Einstellung "Bewegung reduzieren").
"""

import html

import numpy as np
import streamlit as st

STIL = """<style>
@keyframes einblenden { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
@keyframes himmel { 0% { background-position: 0% 50%; } 50% { background-position: 100% 50%; } 100% { background-position: 0% 50%; } }
@keyframes puls { 0% { box-shadow: 0 0 0 0 rgba(15,118,110,.45); } 70% { box-shadow: 0 0 0 12px rgba(15,118,110,0); } 100% { box-shadow: 0 0 0 0 rgba(15,118,110,0); } }
@keyframes wachsen { from { transform: scaleY(0); } to { transform: scaleY(1); } }
@keyframes schweben { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }
@keyframes sonne { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }

[data-testid="stHeader"] { background: transparent; }
.stApp { background: linear-gradient(180deg, #e8f4f1 0%, #f5faf9 35%, #ffffff 100%); }
[data-testid="stMainBlockContainer"] { animation: einblenden .45s ease-out; max-width: 1200px; padding-top: 2rem; }
h1, h2, h3 { letter-spacing: -0.01em; }

/* Karten mit Rahmen: weich, leicht schwebend */
[data-testid="stVerticalBlockBorderWrapper"], div[data-testid="stVerticalBlock"][class*="border"] {
  background: rgba(255,255,255,.9); border-radius: 18px !important;
  box-shadow: 0 4px 18px rgba(15,60,50,.07); transition: transform .2s ease, box-shadow .2s ease; }
[data-testid="stVerticalBlockBorderWrapper"]:hover { transform: translateY(-3px); box-shadow: 0 12px 30px rgba(15,60,50,.13); }

/* Knoepfe */
.stButton > button, .stDownloadButton > button { border-radius: 999px; font-weight: 600;
  transition: transform .15s ease, box-shadow .15s ease, filter .15s ease; }
.stButton > button:hover, .stDownloadButton > button:hover { transform: translateY(-2px);
  box-shadow: 0 8px 18px rgba(15,118,110,.25); }
[data-testid="stBaseButton-primary"] { background: linear-gradient(90deg, #0f766e, #0e9f6e) !important;
  border: none !important; color: #fff !important; }
[data-testid="stBaseButton-primary"]:hover { filter: brightness(1.08); }

/* Eingaben und Auswahllisten */
[data-baseweb="select"] > div, .stTextInput input, .stTextArea textarea { border-radius: 12px !important;
  transition: box-shadow .2s ease, border-color .2s ease; }
[data-baseweb="select"] > div:hover, .stTextInput input:focus, .stTextArea textarea:focus {
  box-shadow: 0 0 0 3px rgba(15,118,110,.18); }
[data-baseweb="popover"] li { transition: background .15s ease, padding-left .15s ease; }
[data-baseweb="popover"] li:hover { padding-left: 1.1rem; }
[data-baseweb="tag"] { background: linear-gradient(90deg, #0f766e, #0891b2) !important; border-radius: 999px !important; }
[data-testid="stExpander"] details { border-radius: 14px; }

/* Startseite */
.held { position: relative; overflow: hidden; border-radius: 26px; padding: 3.2rem 2.8rem 2.2rem; color: #fff;
  background: linear-gradient(120deg, #0c4a6e, #0f766e, #a16207, #0c4a6e); background-size: 300% 300%;
  animation: himmel 18s ease infinite, einblenden .6s ease-out; box-shadow: 0 20px 50px rgba(12,74,110,.25); }
.held .sonne { position: absolute; right: -60px; top: -60px; width: 240px; height: 240px; border-radius: 50%;
  background: radial-gradient(circle, rgba(253,224,71,.55), rgba(253,224,71,0) 65%); animation: sonne 30s linear infinite; }
.held h1 { color: #fff !important; font-size: 3.1rem; line-height: 1.08; margin: 0 0 .8rem; padding: 0; }
.held p.unter { font-size: 1.2rem; opacity: .93; max-width: 46rem; margin: 0; }
.held .chips { display: flex; gap: .6rem; flex-wrap: wrap; margin: 1.3rem 0 1.8rem; }
.held .chip { background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.32); padding: .45rem 1rem;
  border-radius: 999px; backdrop-filter: blur(4px); animation: schweben 4s ease-in-out infinite; }
.held .chip:nth-child(2) { animation-delay: .7s; } .held .chip:nth-child(3) { animation-delay: 1.4s; }
.streifen { display: flex; height: 70px; border-radius: 12px; overflow: hidden; box-shadow: 0 6px 18px rgba(0,0,0,.18); }
.streifen div { flex: 1; transform-origin: bottom; animation: wachsen .7s ease-out both; }
.streifen-text { font-size: .88rem; opacity: .9; margin-top: .5rem; }
.held .streifen-text { color: #fff; }

/* Schrittanzeige */
.schritte { display: flex; gap: .45rem; align-items: center; margin: .3rem 0 1.6rem; }
.schritt { display: flex; align-items: center; gap: .5rem; color: #64748b; font-weight: 600; font-size: .93rem; white-space: nowrap; }
.schritt .punkt { width: 2.1rem; height: 2.1rem; border-radius: 50%; display: grid; place-items: center;
  background: #e2e8f0; color: #475569; transition: all .3s ease; }
.schritt.fertig .punkt { background: #0f766e; color: #fff; }
.schritt.jetzt { color: #0f766e; }
.schritt.jetzt .punkt { background: #0f766e; color: #fff; animation: puls 1.8s infinite; }
.linie { flex: 1; height: 3px; border-radius: 3px; background: #e2e8f0; min-width: 1rem; }
.linie.fertig { background: linear-gradient(90deg, #0f766e, #14b8a6); }

@media (max-width: 800px) { .schritt .name { display: none; } .held { padding: 2rem 1.4rem; } .held h1 { font-size: 2.1rem; } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
</style>"""

# Blau (wenige Tage) -> Weiss -> Rot (viele Tage), wie die bekannten "Warming Stripes"
_STUFEN = ["#2166ac", "#67a9cf", "#f7f7f7", "#ef8a62", "#b2182b"]


def stil():
    st.html(STIL)


def _farbe(t):
    """t in [0, 1] -> Farbe auf der Blau-Weiss-Rot-Skala."""
    t = min(max(t, 0.0), 1.0) * (len(_STUFEN) - 1)
    i = min(int(t), len(_STUFEN) - 2)
    a = np.array([int(_STUFEN[i][k:k + 2], 16) for k in (1, 3, 5)])
    b = np.array([int(_STUFEN[i + 1][k:k + 2], 16) for k in (1, 3, 5)])
    r, g, bl = (a + (b - a) * (t - i)).round().astype(int)
    return f"#{r:02x}{g:02x}{bl:02x}"


def streifen(reihe, einheit=""):
    """Waermestreifen: ein Streifen je Jahr, Farbe nach Abweichung vom Mittel.

    reihe: pandas Series (Index = Jahr), z. B. Hitzetage pro Jahr.
    """
    reihe = reihe.dropna()
    if reihe.empty:
        return ""
    mitte = reihe.mean()
    spanne = max(abs(reihe - mitte).max(), 1e-9)
    teile = []
    for n, (jahr, wert) in enumerate(reihe.items()):
        farbe = _farbe(0.5 + (wert - mitte) / spanne / 2)
        teile.append(f'<div style="background:{farbe};animation-delay:{n * 12}ms" '
                     f'title="{int(jahr)}: {wert:.0f} {html.escape(einheit)}"></div>')
    return f'<div class="streifen">{"".join(teile)}</div>'


def start(titel, text, chips, streifen_html="", streifen_text=""):
    """Startseite mit bewegtem Himmel und Waermestreifen."""
    chip_html = "".join(f'<span class="chip">{html.escape(c)}</span>' for c in chips)
    unten = (f'{streifen_html}<div class="streifen-text">{html.escape(streifen_text)}</div>'
             if streifen_html else "")
    st.html(f'<div class="held"><div class="sonne"></div><h1>{html.escape(titel)}</h1>'
            f'<p class="unter">{html.escape(text)}</p><div class="chips">{chip_html}</div>'
            f'{unten}</div>')


def schritte(aktuell, namen):
    """Fortschritt oben: erledigte Schritte mit Haken, der aktuelle pulsiert."""
    teile = []
    for n, name in enumerate(namen, 1):
        zustand = "fertig" if n < aktuell else "jetzt" if n == aktuell else ""
        zeichen = "✓" if n < aktuell else str(n)
        if n > 1:
            teile.append(f'<div class="linie {"fertig" if n <= aktuell else ""}"></div>')
        teile.append(f'<div class="schritt {zustand}"><div class="punkt">{zeichen}</div>'
                     f'<span class="name">{html.escape(name)}</span></div>')
    st.html(f'<div class="schritte">{"".join(teile)}</div>')
