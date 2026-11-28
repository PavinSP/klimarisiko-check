"""
Animierte Figuren fuer den Sprachassistenten.

Jede Figur ist ein SVG mit demselben Gesicht. Der Mund folgt der Lautstaerke des
Agenten (CSS-Variable --mund), ein Ring zeigt, wann zugehoert wird (--ein).
Zustaende ueber data-zustand: ruhe, verbinde, hoert, spricht.

Auswahl in .streamlit/secrets.toml:  KLIMA_FIGUR = "erde"
Vorschau aller Figuren:              streamlit run figuren_vorschau.py
"""

import json

STANDARD = "erde"


def _gesicht(x, y, s=1.0, farbe="#3d2c2e"):
    """Augen, Wangen, Laecheln und ein Mund, der sich beim Sprechen oeffnet."""
    return f"""<g transform="translate({x} {y}) scale({s})"><g class="blick">
  <g class="augen">
    <ellipse cx="-12" cy="0" rx="4.6" ry="5.8" fill="{farbe}"/>
    <ellipse cx="12" cy="0" rx="4.6" ry="5.8" fill="{farbe}"/>
    <circle cx="-10.4" cy="-2.2" r="1.7" fill="#fff"/>
    <circle cx="13.6" cy="-2.2" r="1.7" fill="#fff"/>
  </g>
  <ellipse class="wange" cx="-21" cy="9" rx="5.5" ry="3.3"/>
  <ellipse class="wange" cx="21" cy="9" rx="5.5" ry="3.3"/>
  <path class="laecheln" d="M-6 9 Q0 15 6 9" fill="none" stroke="{farbe}"
        stroke-width="2.6" stroke-linecap="round"/>
  <ellipse class="mund" cx="0" cy="12.5" rx="5.6" ry="5.4" fill="#7a2e3b"/>
</g></g>"""


def _svg(inhalt):
    return f'<svg viewBox="0 0 120 120" aria-hidden="true" focusable="false">{inhalt}</svg>'


# --- Wolke --------------------------------------------------------------
_WOLKE_FORM = ('<circle cx="38" cy="66" r="22"/><circle cx="60" cy="52" r="28"/>'
               '<circle cx="84" cy="64" r="22"/><rect x="18" y="60" width="86" height="34" rx="17"/>')
_WOLKE = _svg(f"""
<defs><linearGradient id="wolke-g" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#dbe9f8"/></linearGradient></defs>
<g fill="#a9c6e6" stroke="#a9c6e6" stroke-width="5" stroke-linejoin="round">{_WOLKE_FORM}</g>
<g fill="url(#wolke-g)">{_WOLKE_FORM}</g>
<ellipse cx="50" cy="40" rx="9" ry="5" fill="#fff" opacity=".8"/>
{_gesicht(61, 72)}""")

# --- Sonne --------------------------------------------------------------
_STRAHLEN = "".join(f'<rect x="56.5" y="3" width="7" height="17" rx="3.5" transform="rotate({i * 30} 60 60)"/>'
                    for i in range(12))
_SONNE = _svg(f"""
<defs><radialGradient id="sonne-g" cx=".4" cy=".35" r=".7">
  <stop offset="0" stop-color="#fff1a8"/><stop offset=".55" stop-color="#ffd23f"/>
  <stop offset="1" stop-color="#ffab1a"/></radialGradient></defs>
<g class="dreht" fill="#ffb627" style="transform-origin:60px 60px;transform-box:view-box">{_STRAHLEN}</g>
<circle cx="60" cy="60" r="35" fill="url(#sonne-g)" stroke="#f29e0c" stroke-width="2"/>
{_gesicht(60, 61)}""")

# --- Regentropfen -------------------------------------------------------
_TROPFEN = _svg(f"""
<defs><linearGradient id="tropfen-g" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#a6dcff"/><stop offset="1" stop-color="#2f8fe0"/></linearGradient></defs>
<g class="quetscht">
  <path d="M60 8 C60 8 99 54 99 78 A39 39 0 0 1 21 78 C21 54 60 8 60 8Z"
        fill="url(#tropfen-g)" stroke="#2477c2" stroke-width="2"/>
  <ellipse cx="40" cy="62" rx="5.5" ry="11" fill="#fff" opacity=".6" transform="rotate(25 40 62)"/>
  {_gesicht(60, 82, .95)}
</g>""")

# --- Blatt --------------------------------------------------------------
_BLATT = _svg(f"""
<defs><linearGradient id="blatt-g" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#a8ec8f"/><stop offset="1" stop-color="#3e9f4b"/></linearGradient></defs>
<g class="schwankt">
  <path d="M60 104 Q57 113 49 117" fill="none" stroke="#3a7d3a" stroke-width="4" stroke-linecap="round"/>
  <path d="M60 8 C99 24 104 78 60 106 C16 78 21 24 60 8Z" fill="url(#blatt-g)"
        stroke="#2f7d3a" stroke-width="2"/>
  <path d="M60 88 L60 103 M60 94 L50 87 M60 94 L70 87" stroke="#2f7d3a" stroke-width="2"
        stroke-linecap="round" opacity=".45"/>
  <path d="M60 14 L60 30 M60 24 L51 18 M60 24 L69 18" stroke="#2f7d3a" stroke-width="2"
        stroke-linecap="round" opacity=".35"/>
  {_gesicht(60, 58)}
</g>""")

# --- Windrad ------------------------------------------------------------
_FLUEGEL = "".join(f'<path d="M60 46 C48 32 51 9 60 1 C69 9 72 32 60 46Z" transform="rotate({w} 60 46)"/>'
                   for w in (0, 120, 240))
_WINDRAD = _svg(f"""
<ellipse cx="60" cy="116" rx="30" ry="4" fill="#8fd07a" opacity=".7"/>
<polygon points="54,60 66,60 71,116 49,116" fill="#eef3f7" stroke="#8fa3b6" stroke-width="2"
         stroke-linejoin="round"/>
<g class="dreht" fill="#f2f6fa" stroke="#8fa3b6" stroke-width="2.2"
   style="transform-origin:60px 46px;transform-box:view-box">{_FLUEGEL}</g>
<circle cx="60" cy="46" r="23" fill="#ffffff" stroke="#8fa3b6" stroke-width="2.5"/>
{_gesicht(60, 47, .74)}""")

# --- Kleine Erde --------------------------------------------------------
_KONTINENTE = ('<path d="M24 40 q9 -9 19 -3 q7 6 1 13 q-8 6 -14 1 q-9 -3 -6 -11Z"/>'
               '<path d="M50 74 q10 -6 18 2 q4 10 -6 14 q-12 2 -12 -16Z"/>'
               '<path d="M66 30 q8 -4 13 3 q2 7 -6 7 q-8 -2 -7 -10Z"/>'
               '<path d="M8 76 q8 -4 12 4 q-2 8 -9 6 q-6 -4 -3 -10Z"/>')
_ERDE = _svg(f"""
<defs><clipPath id="erde-c"><circle cx="60" cy="60" r="39"/></clipPath>
  <radialGradient id="erde-g" cx=".38" cy=".32" r=".75">
  <stop offset="0" stop-color="#8fd0ff"/><stop offset="1" stop-color="#2a86d0"/></radialGradient></defs>
<circle cx="60" cy="60" r="44" fill="#d4ecff" opacity=".7"/>
<circle cx="60" cy="60" r="39" fill="url(#erde-g)"/>
<g clip-path="url(#erde-c)"><g class="laeuft" fill="#6cc070">
  {"".join(f'<g transform="translate({x} 0)">{_KONTINENTE}</g>' for x in (0, 80, 160))}
</g></g>
<circle cx="60" cy="60" r="39" fill="none" stroke="#1f6fb2" stroke-width="2"/>
{_gesicht(60, 64)}""")


# Reihenfolge = Reihenfolge in der Vorschau
FIGUREN = {
    "wolke":   {"name": "Wolki",  "art": "Wolke · cloud",            "svg": _WOLKE},
    "sonne":   {"name": "Sonni",  "art": "Sonne · sun",              "svg": _SONNE},
    "tropfen": {"name": "Tropfi", "art": "Regentropfen · raindrop",  "svg": _TROPFEN},
    "blatt":   {"name": "Blatti", "art": "Blatt · leaf",             "svg": _BLATT},
    "windrad": {"name": "Windi",  "art": "Windrad · wind turbine",   "svg": _WINDRAD},
    "erde":    {"name": "Erdi",   "art": "Kleine Erde · tiny Earth", "svg": _ERDE},
}


def figur(schluessel):
    """Die gewaehlte Figur, sonst die Standardfigur."""
    return FIGUREN.get((schluessel or "").strip().lower(), FIGUREN[STANDARD])


CSS = """
.figur { --mund: 0; --ein: 0; position: relative; width: 100%; aspect-ratio: 1; }
.figur svg { width: 100%; height: 100%; overflow: visible; display: block;
             filter: drop-shadow(0 6px 8px rgba(40, 60, 90, .18));
             animation: wippen 3.2s ease-in-out infinite; transform-origin: 50% 85%; }
.figur[data-zustand="spricht"] svg { animation-duration: 1.2s; }
.figur[data-zustand="hoert"] svg { animation: lauschen 2.6s ease-in-out infinite; }
.figur[data-zustand="verbinde"] svg { animation: nachdenken 1.6s ease-in-out infinite; }
@keyframes wippen { 0%, 100% { transform: translateY(0) } 50% { transform: translateY(-5%) } }
@keyframes lauschen { 0%, 100% { transform: rotate(-6deg) } 50% { transform: rotate(-3deg) translateY(-3%) } }
@keyframes nachdenken { 0%, 100% { transform: rotate(4deg) } 50% { transform: rotate(-4deg) } }

.augen { transform-box: fill-box; transform-origin: center; animation: blinzeln 4.8s infinite; }
@keyframes blinzeln { 0%, 93%, 100% { transform: scaleY(1) } 96% { transform: scaleY(.1) } }
.blick { transition: transform .35s ease; }
.figur[data-zustand="hoert"] .blick { transform: translate(-2px, -2px); }
.figur[data-zustand="verbinde"] .blick { transform: translate(3px, -4px); }
.wange { fill: #ff8fa3; opacity: .55; }
.mund { transform-box: fill-box; transform-origin: 50% 0;
        transform: scaleY(calc(var(--mund) * 1.15)); }
.laecheln { opacity: calc(1 - var(--mund) * 6); }

.dreht { animation: drehen 14s linear infinite; }
.figur[data-zustand="spricht"] .dreht { animation-duration: 4s; }
@keyframes drehen { to { transform: rotate(360deg) } }
.schwankt { transform-box: fill-box; transform-origin: 50% 100%; animation: schwanken 3.4s ease-in-out infinite; }
@keyframes schwanken { 0%, 100% { transform: rotate(-4deg) } 50% { transform: rotate(4deg) } }
.quetscht { transform-box: fill-box; transform-origin: 50% 100%; animation: quetschen 2.4s ease-in-out infinite; }
@keyframes quetschen { 0%, 100% { transform: scale(1, 1) } 50% { transform: scale(1.04, .96) } }
.laeuft { animation: laufen 18s linear infinite; }
@keyframes laufen { to { transform: translateX(-80px) } }

.ohr { position: absolute; inset: 4%; border-radius: 50%; pointer-events: none; opacity: 0;
       border: 3px solid #4f9ff0; transition: opacity .3s; }
.figur[data-zustand="hoert"] .ohr { opacity: calc(.25 + var(--ein) * 2);
       transform: scale(calc(1.02 + var(--ein) * .3)); }

.schwebe { position: fixed; right: 28px; bottom: 28px; width: 140px; z-index: 1000000;
           touch-action: none; cursor: grab; user-select: none;
           animation: schweben 10s ease-in-out infinite, rein .5s cubic-bezier(.3, 1.6, .5, 1);
           transition: scale .8s ease, opacity .8s ease; font-family: system-ui, sans-serif; }
.schwebe.gezogen { animation: none; cursor: grabbing; }
.schwebe.geht { scale: .2; opacity: 0; }
@keyframes schweben { 0%, 100% { translate: 0 0 } 25% { translate: -28px -18px }
                      50% { translate: -6px -32px } 75% { translate: -36px -6px } }
@keyframes rein { from { scale: .2; opacity: 0 } }
.blase { position: absolute; bottom: 100%; right: 10px; width: max-content; max-width: 300px;
         margin-bottom: 6px; padding: 10px 14px; border-radius: 16px 16px 4px 16px;
         background: #ffffff; color: #1f2a37; font-size: 14px; line-height: 1.35;
         box-shadow: 0 6px 18px rgba(30, 50, 80, .18); display: -webkit-box;
         -webkit-line-clamp: 6; transition: opacity .25s ease; -webkit-box-orient: vertical; overflow: hidden; }
.blase[hidden] { display: none; }
.stopp { position: absolute; top: 2px; right: 0; width: 30px; height: 30px; border-radius: 50%;
         border: 0; background: #ffffff; color: #c0392b; font-size: 13px; cursor: pointer;
         box-shadow: 0 2px 8px rgba(30, 50, 80, .25); z-index: 1; }
.stopp:focus-visible { outline: 3px solid #4f9ff0; outline-offset: 2px; }
@media (max-width: 640px) { .schwebe { width: 104px; right: 14px; bottom: 14px; } }
@media (prefers-reduced-motion: reduce) {
  .figur svg, .augen, .dreht, .schwankt, .quetscht, .laeuft, .schwebe { animation: none !important; }
}
"""

# Gemeinsame Hilfsfunktionen fuer App und Vorschau (werden vor das Modul gesetzt)
JS = "const FIGUR_CSS = " + json.dumps(CSS) + ";\n" + """
function figurElement(svg, name) {
  const el = document.createElement("div");
  el.className = "figur"; el.dataset.zustand = "ruhe";
  el.setAttribute("role", "img"); el.setAttribute("aria-label", name);
  el.innerHTML = svg + '<span class="ohr" aria-hidden="true"></span>';   // SVG aus figuren.py
  return el;
}

// Mund und Zuhoer-Ring folgen der Lautstaerke: quelle() liefert { aus, ein } zwischen 0 und 1.
function belebe(el, quelle) {
  let mund = 0, ein = 0, aktiv = true;
  const schritt = () => {
    if (!aktiv) return;
    const { aus = 0, ein: e = 0 } = quelle() || {};
    const zustand = el.dataset.zustand;
    mund += ((zustand === "spricht" ? Math.min(1, aus * 3.2) : 0) - mund) * 0.45;
    ein += ((zustand === "hoert" ? Math.min(1, e * 3) : 0) - ein) * 0.3;
    el.style.setProperty("--mund", mund.toFixed(3));
    el.style.setProperty("--ein", ein.toFixed(3));
    requestAnimationFrame(schritt);
  };
  requestAnimationFrame(schritt);
  return () => { aktiv = false; };
}

// Figur, die ueber der ganzen Seite schwebt; liegt direkt in <body>, damit sie
// Neuberechnungen der Seite ueberlebt.
function schwebendeFigur({ svg, name, endeText, ende }) {
  document.getElementById("klima-figur")?.__weg?.(true);
  const host = document.createElement("div");
  host.id = "klima-figur";
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = '<style>' + FIGUR_CSS + '</style><div class="schwebe">'
    + '<div class="blase" hidden></div><button class="stopp" type="button">&#9632;</button></div>';
  const schwebe = root.querySelector(".schwebe");
  const blase = root.querySelector(".blase");
  const stopp = root.querySelector(".stopp");
  const fig = figurElement(svg, name);
  schwebe.append(fig);
  stopp.title = endeText; stopp.setAttribute("aria-label", endeText);
  stopp.onclick = (e) => { e.stopPropagation(); ende?.(); };
  document.body.append(host);

  // Mit Maus oder Finger verschieben
  schwebe.addEventListener("pointerdown", (e) => {
    if (e.target === stopp) return;
    const r = schwebe.getBoundingClientRect();
    const dx = e.clientX - r.left, dy = e.clientY - r.top;
    schwebe.classList.add("gezogen"); schwebe.setPointerCapture(e.pointerId);
    const ziehen = (m) => {
      const x = Math.min(Math.max(0, m.clientX - dx), innerWidth - r.width);
      const y = Math.min(Math.max(0, m.clientY - dy), innerHeight - r.height);
      Object.assign(schwebe.style, { left: x + "px", top: y + "px", right: "auto", bottom: "auto" });
    };
    const los = () => { schwebe.removeEventListener("pointermove", ziehen); schwebe.classList.remove("gezogen"); };
    schwebe.addEventListener("pointermove", ziehen);
    schwebe.addEventListener("pointerup", los, { once: true });
    schwebe.addEventListener("pointercancel", los, { once: true });
  });

  let quelle = () => null;
  const halt = belebe(fig, () => quelle());
  const api = {
    zustand(z) { fig.dataset.zustand = z; },
    // Lange Antworten in kurzen Stuecken (1-2 Saetze) zeigen, etwa im Sprechtempo
    sage(text) {
      clearTimeout(api.takt);
      const t = (text || "").trim();
      blase.hidden = !t;
      if (!t) { blase.textContent = ""; return; }
      const saetze = t.match(/[^.!?…]+[.!?…]*\\s*/g) || [t];
      const teile = []; let stueck = "";
      for (const satz of saetze) {
        if (stueck && (stueck + satz).length > 160) { teile.push(stueck.trim()); stueck = satz; }
        else stueck += satz;
      }
      if (stueck.trim()) teile.push(stueck.trim());
      let i = 0;
      const weiter = () => {
        blase.textContent = teile[i];
        i += 1;
        if (i < teile.length) api.takt = setTimeout(weiter, Math.max(2500, teile[i - 1].length * 65));
      };
      weiter();
    },
    lautstaerke(f) { quelle = f; },
    weg(sofort) {
      if (api.fort) return; api.fort = true; clearTimeout(api.takt);
      schwebe.classList.add("geht");
      setTimeout(() => { halt(); host.remove(); }, sofort ? 0 : 850);
    },
  };
  host.__weg = api.weg;
  return api;
}
"""
