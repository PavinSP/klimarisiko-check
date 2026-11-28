"""
Aussehen der App: Klima-Thema, Startseite, Schrittanzeige und Waermestreifen.

Nur Darstellung, keine Logik. Alle Animationen entfallen bei
'prefers-reduced-motion' (Betriebssystem-Einstellung "Bewegung reduzieren").
"""

import html
import os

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
/* Streamlit Cloud legt eine Werkzeugleiste (Share, Stern, GitHub) ueber die Kopfzeile und
   verdeckt DE/EN. Sie wird ausgeblendet; die Schalter liegen ausserdem tiefer. */
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {
  visibility: hidden !important; pointer-events: none !important; }
.st-key-umschalter { position: relative; z-index: 1002; margin-top: .6rem; }
/* Startbild */
@keyframes feeschweben { 0%, 100% { transform: translateY(0) rotate(-2deg); } 50% { transform: translateY(-14px) rotate(2deg); } }
@keyframes glitzer { 0%, 100% { opacity: .15; transform: scale(.6); } 50% { opacity: 1; transform: scale(1.1); } }
.intro { text-align: center; padding: 6vh 1rem 1rem; animation: einblenden .8s ease-out both; }
.intro .logo { width: 190px; height: 190px; animation: feeschweben 5s ease-in-out infinite;
  filter: drop-shadow(0 18px 28px rgba(15,118,110,.35)); }
.intro h1 { font-size: 4rem; margin: .6rem 0 .2rem; color: #0f766e; letter-spacing: -.02em; }
.intro .tagline { font-size: 1.4rem; opacity: .85; margin: 0 0 1.4rem; }
.intro .funken { position: relative; height: 0; }
.intro .funken span { position: absolute; font-size: 1.6rem; animation: glitzer 3s ease-in-out infinite; }
.kopflogo { display: flex; align-items: center; gap: .6rem; font-weight: 700; font-size: 1.5rem; }
.kopflogo img { width: 42px; height: 42px; }
.kopflogo small { font-weight: 400; font-size: .85rem; opacity: .7; display: block; margin-top: -.25rem; }
.stApp { isolation: isolate; }
.stApp::before, .stApp::after { content: ""; position: fixed; pointer-events: none; z-index: -1; }
[data-testid="stMainBlockContainer"] { max-width: 1200px; padding-top: 3rem; padding-bottom: 7rem; }
@keyframes seite0 { from { opacity: 0; top: 18px; } to { opacity: 1; top: 0; } }
@keyframes seite1 { from { opacity: 0; top: 18px; } to { opacity: 1; top: 0; } }
@keyframes seite2 { from { opacity: 0; top: 18px; } to { opacity: 1; top: 0; } }
@keyframes seite3 { from { opacity: 0; top: 18px; } to { opacity: 1; top: 0; } }
@keyframes seite4 { from { opacity: 0; top: 18px; } to { opacity: 1; top: 0; } }
@keyframes seite5 { from { opacity: 0; top: 18px; } to { opacity: 1; top: 0; } }
@keyframes seite6 { from { opacity: 0; top: 18px; } to { opacity: 1; top: 0; } }

/* Waehrend die Seite neu rechnet: sanft abblenden statt hart grau */
[data-testid="stElementContainer"], [data-testid="stVerticalBlock"] { transition: opacity .35s ease; }
[data-stale="true"] { opacity: .15 !important; transition: opacity .3s ease .2s !important; }

/* Suchvorschlaege: ruhige Liste, linksbuendig */
.st-key-vorschlaege { gap: .45rem !important; }
.st-key-vorschlaege button { justify-content: flex-start !important; text-align: left !important;
  border-radius: 14px !important; border: 1px solid #d5e8e2 !important; background: rgba(255,255,255,.95) !important;
  padding: .6rem 1.1rem !important; min-height: 0 !important; box-shadow: 0 1px 3px rgba(15,60,50,.05) !important;
  font-weight: 400 !important; color: #12302a !important; }
.st-key-vorschlaege button > div, .st-key-vorschlaege button p { justify-content: flex-start !important;
  text-align: left !important; width: 100%; }
.st-key-vorschlaege button:hover { transform: translateX(6px) !important; border-color: #0f766e !important;
  background: #effaf6 !important; box-shadow: 0 6px 16px rgba(15,118,110,.12) !important; }
.st-key-vorschlaege > div { animation: einblenden .35s ease-out both; }
.st-key-vorschlaege > div:nth-child(1) { animation-delay: 45ms; }
.st-key-vorschlaege > div:nth-child(2) { animation-delay: 90ms; }
.st-key-vorschlaege > div:nth-child(3) { animation-delay: 135ms; }
.st-key-vorschlaege > div:nth-child(4) { animation-delay: 180ms; }
.st-key-vorschlaege > div:nth-child(5) { animation-delay: 225ms; }
.st-key-vorschlaege > div:nth-child(6) { animation-delay: 270ms; }
.st-key-vorschlaege > div:nth-child(7) { animation-delay: 315ms; }

/* Sprachassistent: immer unten rechts */
.st-key-assistent_dock { position: fixed !important; right: 28px; bottom: 26px; z-index: 1000;
  width: auto !important; max-width: 340px; }
.st-key-seitenwechsel { display: none !important; }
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


def _svg_url(svg):
    """SVG als CSS-Hintergrund. Vollstaendig URL-kodiert, damit kein '<' im Style-Block steht."""
    from urllib.parse import quote
    return f'url("data:image/svg+xml;charset=utf-8,{quote(svg, safe="")}")'


def _huegel(farben, mond=False):
    """Drei Huegelketten (Mainfranken: Weinberge, Felder) als SVG fuer den unteren Rand."""
    a, b, c = farben
    m = "<circle cx='1260' cy='60' r='34' fill='#f5f1d6' opacity='.85'/>" if mond else ""
    return _svg_url(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 320' preserveAspectRatio='none'>"
        f"{m}<path fill='{a}' d='M0 210 C220 150 380 190 560 165 C760 135 920 185 1100 160 C1250 140 1350 170 1440 160 V320 H0Z'/>"
        f"<path fill='{b}' d='M0 250 C180 215 360 245 540 225 C760 200 940 245 1160 220 C1290 205 1380 225 1440 220 V320 H0Z'/>"
        f"<path fill='{c}' d='M0 290 C240 265 420 285 660 270 C900 255 1100 290 1440 270 V320 H0Z'/></svg>")


_STERNE = ", ".join(f"radial-gradient(1.6px 1.6px at {x}% {y}%, rgba(255,255,255,.95), transparent)"
                    for x, y in [(8, 12), (17, 30), (26, 8), (34, 22), (43, 15), (52, 35), (61, 9),
                                 (69, 27), (77, 18), (86, 33), (93, 11), (12, 45), (39, 48), (58, 52),
                                 (81, 47), (5, 60), (97, 58), (48, 4)])


def _streifen_verlauf(farben, deckkraft):
    if not farben:
        farben = _STUFEN
    schritt = 100 / len(farben)
    teile = [f"{f} {i * schritt:.2f}% {(i + 1) * schritt:.2f}%" for i, f in enumerate(farben)]
    return f"linear-gradient(90deg, {', '.join(teile)})", deckkraft


def _hintergrund(name, dunkel, streifen_farben=None):
    if name == "landschaft":
        if dunkel:
            return f"""
.stApp {{ background: linear-gradient(180deg, #08131f 0%, #0d2130 55%, #12302f 100%) fixed; }}
.stApp::before {{ inset: 0; background: {_STERNE}; opacity: .7; }}
.stApp::after {{ left: 0; right: 0; bottom: 0; height: 34vh; background: {_huegel(('#173a3a', '#12302f', '#0d2424'), mond=True)} bottom / 100% 100% no-repeat; opacity: .95; }}"""
        return f"""
.stApp {{ background: linear-gradient(180deg, #cfe8f5 0%, #e9f4f2 45%, #f6f8ee 100%) fixed; }}
.stApp::after {{ left: 0; right: 0; bottom: 0; height: 34vh; background: {_huegel(('#cfe5c8', '#b9d9b0', '#9fcb98'))} bottom / 100% 100% no-repeat; opacity: .75; }}"""
    if name == "streifen":
        verlauf, deck = _streifen_verlauf(streifen_farben, .32 if dunkel else .22)
        grund = "linear-gradient(180deg, #0a1a22 0%, #0f2429 100%)" if dunkel else \
                "linear-gradient(180deg, #f3f8f7 0%, #ffffff 100%)"
        return f"""
.stApp {{ background: {grund} fixed; }}
.stApp::before {{ left: 0; right: 0; top: 0; height: 100vh; background: {verlauf}; opacity: {deck};
  -webkit-mask-image: linear-gradient(180deg, #000 0%, rgba(0,0,0,.35) 35%, transparent 75%);
  mask-image: linear-gradient(180deg, #000 0%, rgba(0,0,0,.35) 35%, transparent 75%); }}"""
    if name == "aurora":
        if dunkel:
            return """
.stApp { background: #071a1f fixed; }
.stApp::before { inset: -20%; filter: blur(60px); opacity: .55; animation: polar 26s ease-in-out infinite alternate;
  background: radial-gradient(40% 30% at 25% 20%, #10b981, transparent 70%),
              radial-gradient(35% 28% at 70% 15%, #6366f1, transparent 70%),
              radial-gradient(30% 25% at 55% 60%, #0891b2, transparent 70%); }
@keyframes polar { from { transform: translate(-3%, -2%) rotate(-3deg); } to { transform: translate(3%, 2%) rotate(3deg); } }"""
        return """
.stApp { background: #f4faf8 fixed; }
.stApp::before { inset: -20%; filter: blur(70px); opacity: .45; animation: polar 30s ease-in-out infinite alternate;
  background: radial-gradient(38% 30% at 20% 15%, #99f6e4, transparent 70%),
              radial-gradient(32% 26% at 78% 20%, #fde68a, transparent 70%),
              radial-gradient(34% 28% at 55% 70%, #bbf7d0, transparent 70%); }
@keyframes polar { from { transform: translate(-3%, -2%) rotate(-3deg); } to { transform: translate(3%, 2%) rotate(3deg); } }"""
    # Standard: Himmel (Tag mit Wolken, Nacht mit Sternen und Mond)
    if dunkel:
        return f"""
.stApp {{ background: linear-gradient(180deg, #061322 0%, #0b2233 50%, #10302f 100%) fixed; }}
.stApp::before {{ inset: 0; background: radial-gradient(60px 60px at 88% 9%, rgba(245,241,214,.9), rgba(245,241,214,.15) 60%, transparent 70%), {_STERNE};
  animation: funkeln 5s ease-in-out infinite alternate; }}
@keyframes funkeln {{ from {{ opacity: .55; }} to {{ opacity: .95; }} }}"""
    return """
.stApp { background: linear-gradient(180deg, #cbe7f6 0%, #e4f2f4 30%, #f3f8ef 70%, #fbfaf4 100%) fixed; }
.stApp::before { inset: 0 -10%; opacity: .9; animation: wolken 70s ease-in-out infinite alternate;
  background: radial-gradient(260px 70px at 14% 10%, rgba(255,255,255,.95), transparent 70%),
              radial-gradient(340px 90px at 66% 7%, rgba(255,255,255,.85), transparent 70%),
              radial-gradient(200px 55px at 42% 20%, rgba(255,255,255,.75), transparent 70%),
              radial-gradient(240px 60px at 88% 24%, rgba(255,255,255,.7), transparent 70%); }
@keyframes wolken { from { transform: translateX(-4%); } to { transform: translateX(4%); } }"""


NACHT = """
.stApp { color-scheme: dark; }
.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
[data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"] { color: #e3efec !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: #9db7b1 !important; }
[data-testid="stVerticalBlockBorderWrapper"] { background: rgba(14,32,36,.82) !important;
  border-color: rgba(120,190,175,.18) !important; box-shadow: 0 6px 22px rgba(0,0,0,.35) !important; }
.stTextInput input, .stTextArea textarea, [data-baseweb="select"] > div, [data-baseweb="input"],
[data-testid="stAudioInput"] > div { background: #12292d !important; color: #e3efec !important;
  border-color: #2a4a4b !important; }
[data-baseweb="popover"] ul, [data-baseweb="menu"], [data-baseweb="popover"] li { background: #12292d !important; color: #e3efec !important; }
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-tertiary"] { background: #12292d !important;
  color: #e3efec !important; border-color: #2a4a4b !important; }
[data-testid="stExpander"] details { background: rgba(14,32,36,.75) !important; border-color: #2a4a4b !important; }
[data-testid="stAlert"] > div { background: rgba(8,145,178,.22) !important; }
[data-testid="stAlert"] p { color: #bfe8f5 !important; }
[data-testid="stSidebar"] { background: #0c1e22 !important; }
.schritt { color: #8fb0a9; } .schritt .punkt { background: #1b3638; color: #cfe3de; } .linie { background: #1b3638; }
.schritt.fertig .punkt, .schritt.jetzt .punkt { background: #14b8a6; color: #04241f; } .schritt.jetzt { color: #5eead4; }
.st-key-vorschlaege button { background: rgba(18,41,45,.95) !important; color: #e3efec !important; border-color: #2a4a4b !important; }
.st-key-vorschlaege button:hover { background: #16393b !important; border-color: #14b8a6 !important; }
.held { box-shadow: 0 20px 50px rgba(0,0,0,.45); }
.st-key-umschalter button { background: #12292d !important; color: #cfe3de !important; border-color: #2a4a4b !important; }
.st-key-umschalter [data-testid="stBaseButton-segmented_controlActive"] { background: #0f766e !important;
  color: #fff !important; border-color: #14b8a6 !important; }
"""

# Kopfzeile: DE/EN und Tag/Nacht als kleine Umschalter
STIL += """<style>
.st-key-umschalter { flex-direction: row !important; justify-content: flex-end; gap: .6rem !important; }
.st-key-umschalter [data-testid="stElementContainer"] { width: auto !important; }
.st-key-umschalter button { padding: .15rem .8rem !important; min-height: 2rem !important; font-weight: 600; }
</style>"""


def logo_url():
    """Das Klimafee-Logo (Blatt mit Feenfluegeln und Funkeln) als Bild-Adresse."""
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 120 120'>"
           "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
           "<stop offset='0' stop-color='#0f766e'/><stop offset='1' stop-color='#34d399'/></linearGradient></defs>"
           "<circle cx='60' cy='60' r='58' fill='url(#g)'/>"
           "<ellipse cx='38' cy='46' rx='21' ry='11' transform='rotate(-35 38 46)' fill='#ffffff' opacity='.88'/>"
           "<ellipse cx='82' cy='46' rx='21' ry='11' transform='rotate(35 82 46)' fill='#ffffff' opacity='.88'/>"
           "<ellipse cx='42' cy='66' rx='15' ry='8' transform='rotate(28 42 66)' fill='#ffffff' opacity='.6'/>"
           "<ellipse cx='78' cy='66' rx='15' ry='8' transform='rotate(-28 78 66)' fill='#ffffff' opacity='.6'/>"
           "<path d='M60 34 C80 52 80 84 60 102 C40 84 40 52 60 34Z' fill='#d9f99d' stroke='#ffffff' stroke-width='2.5'/>"
           "<path d='M60 46 V96' stroke='#0f766e' stroke-width='2.6' stroke-linecap='round'/>"
           "<path d='M60 62 L49 54 M60 74 L48 66 M60 62 L71 54 M60 74 L72 66' stroke='#0f766e' stroke-width='2' stroke-linecap='round'/>"
           "<path d='M98 20 l3.4 9 9 3.4 -9 3.4 -3.4 9 -3.4 -9 -9 -3.4 9 -3.4z' fill='#fde68a'/>"
           "<path d='M22 30 l2 5 5 2 -5 2 -2 5 -2 -5 -5 -2 5 -2z' fill='#fef9c3'/></svg>")
    return _svg_url(svg)[5:-2]          # nur die Adresse ohne url("...")


def logo_img(klasse="logo"):
    return f'<img class="{klasse}" alt="Klimafee" src="{logo_url()}">'


def intro(name, tagline, knopf_hinweis=""):
    """Startbild: schwebendes Logo, Name und Leitsatz."""
    funken = "".join(f'<span style="left:{x}%;top:{y}px;animation-delay:{d}s">✨</span>'
                     for x, y, d in [(30, -150, 0), (68, -170, .8), (22, -60, 1.6), (76, -80, 2.2)])
    st.html(f'<div class="intro"><div class="funken">{funken}</div>{logo_img()}'
            f'<h1>{html.escape(name)}</h1><p class="tagline">{html.escape(tagline)}</p></div>')


def kopf(name, tagline):
    st.html(f'<div class="kopflogo">{logo_img("")}<div>{html.escape(name)}'
            f'<small>{html.escape(tagline)}</small></div></div>')


def stil(schritt=0, dunkel=False, streifen_farben=None):
    """Globales Aussehen. Der Animationsname wechselt mit dem Schritt, deshalb blendet
    jede neue Seite weich ein, waehrend normale Aktualisierungen ruhig bleiben.
    Hintergrund: Huegel (Standard); zum Ausprobieren KLIMA_HINTERGRUND=himmel|streifen|aurora."""
    name = os.environ.get("KLIMA_HINTERGRUND", "landschaft")
    # Nur Deckkraft und 'top' animieren: 'transform' wuerde den festen Assistenten-Knopf verschieben
    st.html(STIL + "<style>" + _hintergrund(name, dunkel, streifen_farben) + (NACHT if dunkel else "")
            + f"""[data-testid="stMainBlockContainer"] {{ position: relative;
      animation: seite{schritt} .55s cubic-bezier(.2,.7,.2,1) both; }}</style>""")
    _nach_oben(key="seitenwechsel", data={"schritt": schritt})


def farben(reihe):
    """Farben der Waermestreifen als Liste (fuer den Streifen-Hintergrund)."""
    reihe = reihe.dropna()
    if reihe.empty:
        return []
    mitte = reihe.mean()
    spanne = max(abs(reihe - mitte).max(), 1e-9)
    return [_farbe(0.5 + (w - mitte) / spanne / 2) for w in reihe]


# Beim Schrittwechsel weich nach oben scrollen
_nach_oben = st.components.v2.component("seitenwechsel", html="<span></span>", js="""
export default function ({ data }) {
  if (window.__klimaSchritt !== undefined && window.__klimaSchritt !== data.schritt) {
    for (const ziel of [document.querySelector('[data-testid="stMain"]'),
                        document.querySelector('[data-testid="stAppViewContainer"]'),
                        document.scrollingElement]) {
      ziel?.scrollTo?.({ top: 0, behavior: "smooth" });
    }
  }
  window.__klimaSchritt = data.schritt;
}""")


def karte(lat, lon, umriss=None, dunkel=False):
    """Kleiner Punkt am Standort und das ausgewertete 1-km-Feld als Rahmen."""
    import pydeck as pdk
    schichten = []
    if umriss:
        schichten.append(pdk.Layer(
            "PolygonLayer", data=[{"polygon": umriss}], get_polygon="polygon", stroked=True,
            filled=True, get_fill_color=[15, 118, 110, 45], get_line_color=[15, 118, 110, 230],
            line_width_min_pixels=2))
    schichten.append(pdk.Layer(
        "ScatterplotLayer", data=[{"lon": lon, "lat": lat}], get_position="[lon, lat]",
        get_radius=25, radius_min_pixels=5, radius_max_pixels=8, get_fill_color=[224, 98, 31, 255],
        stroked=True, get_line_color=[255, 255, 255, 255], line_width_min_pixels=2))
    mitte_lat = sum(p[1] for p in umriss) / 4 if umriss else lat     # ganzes Feld im Blick
    mitte_lon = sum(p[0] for p in umriss) / 4 if umriss else lon
    return pdk.Deck(layers=schichten, map_style="dark" if dunkel else "light",
                    initial_view_state=pdk.ViewState(latitude=mitte_lat, longitude=mitte_lon,
                                                     zoom=12.6, pitch=0))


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
