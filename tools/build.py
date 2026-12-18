"""Builds the animated SVG cards for the GitHub profile README.

    python tools/build.py

Writes assets/dark/*.svg and assets/light/*.svg. Each SVG embeds only the
glyphs it uses (Geist + JetBrains Mono, both SIL OFL 1.1), so the cards look
the same on every system and text widths can be measured exactly.
Design language: dark product-UI canvas, hairline panels, one emerald accent.

Put these in tools/fonts/ first (not committed): Geist-Variable-latin.woff2
(github.com/vercel/geist-font), JetBrainsMono-Regular.ttf and JetBrainsMono-Medium.ttf
(github.com/JetBrains/JetBrainsMono). Needs: pip install fonttools brotli
"""
from __future__ import annotations

import base64
import html
import io
import math
import random
from collections import defaultdict
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "tools" / "fonts"
W = 880

THEMES = {
    "dark": dict(
        bg="#0b0c0e", surface="#0f1011", surface2="#141516", surface3="#18191a",
        hair="#23252a", hair2="#34343a", ink="#f7f8f8", muted="#d0d6e0", subtle="#8a8f98",
        tert="#62666d", accent="#42d392", accent2="#7ee8b8", on_accent="#03140c",
        red="#eb5757", orange="#f2994a", yellow="#f2c94c", blue="#5e9bd2", dot="#2a2c31",
        glow=0.16,
    ),
    "light": dict(
        bg="#ffffff", surface="#ffffff", surface2="#f6f7f7", surface3="#eef0f1",
        hair="#e4e6e9", hair2="#d3d6db", ink="#0b0c0d", muted="#33373d", subtle="#5f646c",
        tert="#8a8f98", accent="#047857", accent2="#10a874", on_accent="#ffffff",
        red="#d64545", orange="#d9822b", yellow="#c99a06", blue="#3b78b8", dot="#dfe2e6",
        glow=0.10,
    ),
}

# ---------------------------------------------------------------- fonts

_geist = TTFont(FONTS / "Geist-Variable-latin.woff2")
FONT_FILES: dict[str, TTFont] = {}
for wght in (400, 500, 600):
    FONT_FILES[f"G{wght // 100}"] = instancer.instantiateVariableFont(_geist, {"wght": wght}, inplace=False)
FONT_FILES["JB4"] = TTFont(FONTS / "JetBrainsMono-Regular.ttf")
FONT_FILES["JB5"] = TTFont(FONTS / "JetBrainsMono-Medium.ttf")
_CMAP = {k: f.getBestCmap() for k, f in FONT_FILES.items()}
_UPM = {k: f["head"].unitsPerEm for k, f in FONT_FILES.items()}


def measure(text: str, font: str, size: float, ls: float = 0) -> float:
    cmap, hmtx = _CMAP[font], FONT_FILES[font]["hmtx"]
    total = 0
    for ch in text:
        g = cmap.get(ord(ch))
        if g is None:
            raise ValueError(f"glyph {ch!r} missing in {font}")
        total += hmtx[g][0]
    return total * size / _UPM[font] + ls * len(text)


def font_face(font: str, chars: set[str]) -> str:
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga", "calt"]
    opts.name_IDs = []
    opts.notdef_outline = True
    f = TTFont()
    buf = io.BytesIO()
    FONT_FILES[font].save(buf)
    buf.seek(0)
    f = TTFont(buf)
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(sorted(chars)) + " ")
    sub.subset(f)
    f.flavor = "woff2"
    out = io.BytesIO()
    f.save(out)
    b64 = base64.b64encode(out.getvalue()).decode()
    return f"@font-face{{font-family:'{font}';src:url(data:font/woff2;base64,{b64}) format('woff2');}}"


# ---------------------------------------------------------------- canvas

BASE_CSS = """
.rise{opacity:0;animation:rise .9s cubic-bezier(.2,.7,.2,1) forwards}
.fade{opacity:0;animation:fade 1s ease forwards}
.grow{transform-box:fill-box;transform-origin:0 50%;transform:scaleX(0);animation:grow 1.4s cubic-bezier(.3,.7,.2,1) forwards}
.pulse{animation:pulse 2.4s ease-in-out infinite}
.blink{animation:blink 1s steps(1) infinite}
.draw{animation:draw 2.6s cubic-bezier(.4,.1,.2,1) forwards}
.spin{transform-box:fill-box;transform-origin:50% 50%;animation:spin 1s linear infinite}
@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes fade{to{opacity:1}}
@keyframes grow{to{transform:scaleX(1)}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}
@keyframes blink{0%{opacity:1}50%{opacity:0}}
@keyframes draw{to{stroke-dashoffset:0}}
@keyframes spin{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){
 .rise,.fade,.grow,.draw{animation:none!important;opacity:1!important;transform:none!important;stroke-dashoffset:0!important}
 .pulse,.blink,.spin,.loop{animation:none!important}
}
"""


class Svg:
    def __init__(self, name: str, h: int, theme: str, label: str):
        self.name, self.h, self.theme, self.label = name, h, theme, label
        self.c = THEMES[theme]
        self.parts: list[str] = []
        self.defs: list[str] = []
        self.css: list[str] = []
        self.used: dict[str, set[str]] = defaultdict(set)
        self._id = 0

    def uid(self, p: str = "i") -> str:
        self._id += 1
        return f"{p}{self._id}"

    def col(self, v: str) -> str:
        return self.c.get(v, v)

    def add(self, s: str) -> None:
        self.parts.append(s)

    def text(self, x, y, s, font="G4", size=14, fill="ink", ls=0, anchor="start", cls="", style="", attrs="") -> str:
        self.used[font].update(s)
        a = f' class="{cls}"' if cls else ""
        st = f' style="{style}"' if style else ""
        lsa = f' letter-spacing="{ls}"' if ls else ""
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" fill="{self.col(fill)}"'
                f'{lsa} text-anchor="{anchor}"{a}{st}{attrs}>{html.escape(s)}</text>')

    def t(self, *a, **k) -> None:
        self.add(self.text(*a, **k))

    def frame(self) -> None:
        c = self.c
        self.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{self.h - 1}" rx="16" fill="{c["surface"]}" stroke="{c["hair"]}"/>')

    def header(self, eyebrow: str, title: str, y: int = 44, delay: float = 0) -> None:
        self.t(40, y, eyebrow, "JB5", 11.5, "accent", ls=1.6, cls="rise", style=f"animation-delay:{delay}s")
        self.t(40, y + 34, title, "G6", 26, "ink", ls=-0.6, cls="rise", style=f"animation-delay:{delay + .1}s")

    def render(self) -> str:
        faces = "".join(font_face(f, ch) for f, ch in sorted(self.used.items()) if ch)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{self.h}" viewBox="0 0 {W} {self.h}" '
                f'role="img" aria-label="{html.escape(self.label)}">'
                f'<title>{html.escape(self.label)}</title>'
                f'<style>{faces}{BASE_CSS}{"".join(self.css)}</style>'
                f'<defs>{"".join(self.defs)}</defs>{"".join(self.parts)}</svg>')


def d(t: float) -> str:
    return f"animation-delay:{t:.2f}s"


def wrap(text: str, font: str, size: float, width: float) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        nxt = f"{cur} {w}".strip()
        if measure(nxt, font, size) <= width:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- hero

PHRASES = [
    "building data-heavy dashboards",
    "Vue 3 · Nuxt · Pinia · Quasar",
    "modernizing legacy systems",
    "from first commit to upkeep",
]


def typing(s: Svg, x: float, y: float, size: float) -> None:
    font = "JB4"
    P, T = 4.6, 4.6 * len(PHRASES)
    cursor_pts: list[tuple[float, float]] = [(0, 0.0)]
    for i, ph in enumerate(PHRASES):
        st = i * P
        n = len(ph)
        dt = 0.055
        pts = [(0.0, 0.0)]
        for k in range(1, n + 1):
            pts.append((st + 0.15 + k * dt, measure(ph[:k], font, size)))
        er0, steps = st + 3.7, 6
        for j in range(1, steps + 1):
            keep = round(n * (1 - j / steps))
            pts.append((er0 + j * 0.06, measure(ph[:keep], font, size) if keep else 0.0))
        cursor_pts += pts[1:]
        cid = s.uid("clip")
        kt = ";".join(f"{t / T:.4f}" for t, _ in pts) + ";1"
        vals = ";".join(f"{v:.1f}" for _, v in pts) + ";0"
        s.defs.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y - size}" width="0" height="{size * 1.5}">'
                      f'<animate attributeName="width" dur="{T}s" repeatCount="indefinite" calcMode="discrete" '
                      f'keyTimes="{kt}" values="{vals}"/></rect></clipPath>')
        s.add(f'<g clip-path="url(#{cid})">{s.text(x, y, ph, font, size, "ink")}</g>')
    cursor_pts.sort()
    kt = ";".join(f"{t / T:.4f}" for t, _ in cursor_pts) + ";1"
    vals = ";".join(f"{x + v + 2:.1f}" for _, v in cursor_pts) + f";{x + 2:.1f}"
    s.add(f'<rect class="blink" x="{x + 2}" y="{y - size + 2}" width="{size * .55:.1f}" height="{size * 1.15:.1f}" rx="1.5" '
          f'fill="{s.c["accent"]}"><animate attributeName="x" dur="{T}s" repeatCount="indefinite" calcMode="discrete" '
          f'keyTimes="{kt}" values="{vals}"/></rect>')


def hero(theme: str) -> Svg:
    s = Svg("hero", 420, theme, "Elham Jafari, Senior Front-End Developer: Vue.js, data-heavy dashboards, enterprise platforms")
    c = s.c
    s.frame()
    # dot grid + breathing glow behind the product panel
    pid, mid, gid = s.uid("dots"), s.uid("mask"), s.uid("glow")
    s.defs.append(f'<pattern id="{pid}" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{c["dot"]}"/></pattern>')
    s.defs.append(f'<radialGradient id="{gid}"><stop offset="0" stop-color="{c["accent"]}" stop-opacity="{c["glow"]}"/>'
                  f'<stop offset="1" stop-color="{c["accent"]}" stop-opacity="0"/></radialGradient>')
    s.defs.append(f'<radialGradient id="{mid}g" cx=".72" cy=".5" r=".55"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>'
                  f'<mask id="{mid}"><rect width="{W}" height="{s.h}" fill="url(#{mid}g)"/></mask>')
    s.add(f'<rect x="1" y="1" width="{W - 2}" height="{s.h - 2}" rx="15" fill="url(#{pid})" mask="url(#{mid})"/>')
    s.css.append("@keyframes breathe{0%,100%{transform:scale(1);opacity:.85}50%{transform:scale(1.12);opacity:1}}"
                 ".breathe{transform-box:fill-box;transform-origin:50% 50%;animation:breathe 7s ease-in-out infinite}")
    s.add(f'<circle class="breathe" cx="668" cy="210" r="230" fill="url(#{gid})"/>')

    # left column
    s.add(f'<circle class="pulse" cx="44.5" cy="60" r="4" fill="{c["accent"]}"/>')
    s.t(56, 64, "SENIOR FRONT-END DEVELOPER", "JB5", 11.5, "subtle", ls=1.6, cls="rise")
    s.t(38, 130, "Elham Jafari", "G6", 56, "ink", ls=-2.4, cls="rise", style=d(.15))
    gt = measure("> ", "JB4", 17)
    s.add(s.text(40, 174, ">", "JB4", 17, "accent", cls="rise", style=d(.3)))
    typing(s, 40 + gt, 174, 17)
    for i, line in enumerate([
        "9 years building and maintaining web applications,",
        "most recently enterprise operations platforms at MCI.",
        "Known for high-quality, low-bug delivery.",
    ]):
        s.t(40, 216 + i * 23, line, "G4", 15.5, "muted", ls=-0.1, cls="rise", style=d(.45 + i * .08))
    stats = [("9+", "years shipping"), ("3", "platforms owned at MCI"), ("4+", "years at MCI")]
    x = 40
    for i, (n, lab) in enumerate(stats):
        dl = .8 + i * .12
        s.t(x, 326, n, "G6", 32, "ink", ls=-1, cls="rise", style=d(dl))
        s.t(x, 348, lab, "JB4", 11, "subtle", cls="rise", style=d(dl + .05))
        wlab = max(measure(lab, "JB4", 11), measure(n, "G6", 32))
        if i < len(stats) - 1:
            s.add(f'<rect class="fade" style="{d(dl)}" x="{x + wlab + 18:.1f}" y="300" width="1" height="52" fill="{c["hair2"]}"/>')
        x += wlab + 37
    x = 40
    for i, tag in enumerate(["Vue 3", "Nuxt", "Pinia", "Quasar", "Vuetify", "AG Grid"]):
        tw = measure(tag, "JB4", 11.5) + 18
        s.add(f'<g class="rise" style="{d(1.2 + i * .07)}"><rect x="{x}" y="368" width="{tw:.1f}" height="24" rx="6" '
              f'fill="{c["surface2"]}" stroke="{c["hair2"]}"/>{s.text(x + 9, 384, tag, "JB4", 11.5, "muted")}</g>')
        x += tw + 7

    # right: product panel (alarm manager mock)
    X, Y, PW, PH = 492, 34, 354, 352
    s.add(f'<g class="rise" style="{d(.35)}">')
    s.add(f'<rect x="{X}" y="{Y}" width="{PW}" height="{PH}" rx="12" fill="{c["surface2"]}" stroke="{c["hair2"]}"/>')
    s.add(f'<path d="M{X + 12} {Y + .5}h{PW - 24}" stroke="#ffffff" stroke-opacity="{.10 if theme == "dark" else 0}"/>')
    s.add(f'<path d="M{X} {Y + 36}h{PW}" stroke="{c["hair"]}"/>')
    for k in range(3):
        s.add(f'<circle cx="{X + 18 + k * 13}" cy="{Y + 18}" r="4" fill="{c["hair2"]}"/>')
    s.t(X + 66, Y + 22, "alv / alarms", "JB4", 11.5, "subtle")
    lw = measure("live", "JB5", 10.5)
    s.add(f'<rect x="{X + PW - lw - 38}" y="{Y + 9}" width="{lw + 26}" height="18" rx="9" fill="{c["accent"]}" fill-opacity=".12"/>')
    s.add(f'<circle class="pulse" cx="{X + PW - lw - 28}" cy="{Y + 18}" r="3" fill="{c["accent"]}"/>')
    s.t(X + PW - lw - 20, Y + 22, "live", "JB5", 10.5, "accent")
    # KPI tiles
    kpis = [("open", "128", "ink"), ("critical", "7", "red"), ("→ tickets", "42", "accent")]
    kw = (PW - 32 - 16) / 3
    for i, (lab, val, colr) in enumerate(kpis):
        kx = X + 16 + i * (kw + 8)
        s.add(f'<rect x="{kx:.1f}" y="{Y + 50}" width="{kw:.1f}" height="50" rx="8" fill="{c["surface"]}" stroke="{c["hair"]}"/>')
        s.t(kx + 11, Y + 67, lab, "JB4", 10, "subtle")
        s.t(kx + 11, Y + 89, val, "G6", 18, colr, ls=-0.4)
    # sparkline
    random.seed(7)
    cx0, cy0, cw, ch = X + 16, Y + 114, PW - 32, 58
    vals, v = [], .5
    for _ in range(28):
        v = min(.92, max(.12, v + random.uniform(-.17, .17)))
        vals.append(v)
    pts = [(cx0 + i * cw / (len(vals) - 1), cy0 + ch - vv * ch) for i, vv in enumerate(vals)]
    line = "M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in pts)
    area = line + f" L{cx0 + cw:.1f} {cy0 + ch} L{cx0} {cy0 + ch} Z"
    ag = s.uid("area")
    s.defs.append(f'<linearGradient id="{ag}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c["accent"]}" stop-opacity=".28"/>'
                  f'<stop offset="1" stop-color="{c["accent"]}" stop-opacity="0"/></linearGradient>')
    for gy in range(3):
        s.add(f'<path d="M{cx0} {cy0 + gy * ch / 2:.1f}h{cw}" stroke="{c["hair"]}" stroke-dasharray="2 4"/>')
    s.add(f'<path class="fade" style="{d(1.6)}" d="{area}" fill="url(#{ag})"/>')
    plen = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) + 2
    s.add(f'<path class="draw" style="{d(.6)};stroke-dasharray:{plen:.0f};stroke-dashoffset:{plen:.0f}" d="{line}" fill="none" '
          f'stroke="{c["accent"]}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>')
    ex, ey = pts[-1]
    s.add(f'<circle class="fade" style="{d(3)}" cx="{ex:.1f}" cy="{ey:.1f}" r="3.5" fill="{c["accent"]}"/>')
    s.add(f'<circle class="pulse" cx="{ex:.1f}" cy="{ey:.1f}" r="8" fill="{c["accent"]}" fill-opacity=".18"/>')
    # alarm rows
    rows = [("red", "ALV-2041", "Link down · bts-teh-118", "new"),
            ("orange", "ALV-2038", "CPU over 90% · node-07", "ack"),
            ("yellow", "ALV-2033", "Disk at 85% · db-02", "ack"),
            ("blue", "ALV-2029", "Latency spike · core-rtr", "ticket"),
            ("red", "ALV-2024", "Service restarted · ipanel", "ticket")]
    ry0, rh = Y + 186, 31
    s.add(f'<path d="M{X} {ry0 - 6}h{PW}" stroke="{c["hair"]}"/>')
    scan = s.uid("scan")
    s.css.append(f"@keyframes {scan}{{0%{{transform:translateY(0);opacity:0}}6%{{opacity:1}}90%{{opacity:1}}100%{{transform:translateY({rh * 4}px);opacity:0}}}}"
                 f".{scan}{{animation:{scan} 5s cubic-bezier(.5,0,.5,1) 2.2s infinite;opacity:0}}")
    s.add(f'<rect class="{scan} loop" x="{X + 1}" y="{ry0}" width="{PW - 2}" height="{rh - 2}" fill="{c["accent"]}" fill-opacity=".07"/>')
    for i, (sev, aid, title, st) in enumerate(rows):
        ry = ry0 + i * rh
        s.add(f'<g class="rise" style="{d(1.0 + i * .14)}">')
        s.add(f'<rect x="{X + 16}" y="{ry + 7}" width="3" height="16" rx="1.5" fill="{c[sev]}"/>')
        s.t(X + 28, ry + 19.5, aid, "JB4", 10.5, "tert")
        s.t(X + 94, ry + 19.5, title, "G4", 12.5, "ink", ls=-0.1)
        if i == 0:  # this alarm becomes a ticket, over and over
            sw = s.uid("swap")
            s.css.append(f"@keyframes {sw}a{{0%,45%{{opacity:1}}55%,95%{{opacity:0}}100%{{opacity:1}}}}"
                         f"@keyframes {sw}b{{0%,45%{{opacity:0}}55%,95%{{opacity:1}}100%{{opacity:0}}}}"
                         f".{sw}a{{animation:{sw}a 6s ease 3s infinite}}.{sw}b{{opacity:0;animation:{sw}b 6s ease 3s infinite}}")
            s.add(f'<g class="{sw}a loop">{pill(s, X + PW - 16, ry + 15, "new", "subtle")}</g>')
            s.add(f'<g class="{sw}b loop">{pill(s, X + PW - 16, ry + 15, "ticket", "accent")}</g>')
        else:
            s.add(pill(s, X + PW - 16, ry + 15, st, "accent" if st == "ticket" else "subtle"))
        s.add("</g>")
        if i < len(rows) - 1:
            s.add(f'<path d="M{X + 16} {ry + rh}h{PW - 32}" stroke="{c["hair"]}" stroke-opacity=".6"/>')
    s.add("</g>")
    return s


def pill(s: Svg, right: float, cy: float, label: str, tone: str) -> str:
    c = s.c
    w = measure(label, "JB5", 10) + 16
    fill = c["accent"] if tone == "accent" else c["hair2"]
    op = ".14" if tone == "accent" else ".55"
    return (f'<rect x="{right - w:.1f}" y="{cy - 9}" width="{w:.1f}" height="18" rx="9" fill="{fill}" fill-opacity="{op}"/>'
            + s.text(right - w / 2, cy + 3.5, label, "JB5", 10, "accent" if tone == "accent" else "muted", anchor="middle"))


# ---------------------------------------------------------------- toolbox

STACK = [
    ("Languages", [("JavaScript", "a"), ("HTML5", "a"), ("CSS3", "a"), ("TypeScript", "i")]),
    ("Frameworks", [("Vue.js 2/3", "a"), ("Nuxt.js", "i"), ("Next.js", "i"), ("React", "i")]),
    ("UI libraries", [("Quasar", ""), ("Vuetify", ""), ("Tailwind CSS", ""), ("Bootstrap", ""), ("AdminLTE", ""), ("jQuery", "")]),
    ("State & data", [("REST APIs", "a"), ("Pinia", ""), ("AG Grid", "")]),
    ("Auth & templates", [("Keycloak", ""), ("JWT", ""), ("JSP", ""), ("Laravel Blade", "")]),
    ("Tools", [("Git", "a"), ("Linux", ""), ("Figma", "")]),
    ("Also familiar", [("Node.js", "f"), ("Java", "f"), ("Laravel", "f"), ("Python", "f"), ("Flutter", "f")]),
]


def toolbox(theme: str) -> Svg:
    rows_h = 46
    s = Svg("toolbox", 112 + rows_h * len(STACK) + 20, theme, "Skills: Vue.js, JavaScript, HTML, CSS advanced; TypeScript, Nuxt, Next, React intermediate; Quasar, Vuetify, Tailwind, Pinia, AG Grid, Keycloak")
    c = s.c
    s.frame()
    s.header("TOOLBOX", "What I build with")
    # legend
    lx = W - 40
    for lab, kind in reversed([("advanced", "a"), ("intermediate", "i"), ("also familiar", "f")]):
        tw = measure(lab, "JB4", 11)
        s.t(lx - tw, 82, lab, "JB4", 11, "subtle", cls="fade", style=d(.3))
        s.add(marker(s, lx - tw - 12, 78, kind, cls="fade", style=d(.3)))
        lx -= tw + 34
    y0 = 112
    for r, (label, items) in enumerate(STACK):
        y = y0 + r * rows_h
        s.add(f'<path class="fade" style="{d(.2 + r * .05)}" d="M40 {y - 8}h{W - 80}" stroke="{c["hair"]}"/>')
        s.t(40, y + 20, label.upper(), "JB5", 10.5, "tert", ls=1.2, cls="rise", style=d(.25 + r * .06))
        x = 210
        for k, (name, lvl) in enumerate(items):
            pad = 30 if lvl in "ai" and lvl else 14
            tw = measure(name, "G5", 13.5, -0.1) + pad + 14
            dl = .3 + r * .06 + k * .04
            stroke = c["accent"] if lvl == "a" else c["hair2"]
            dash = ' stroke-dasharray="3 3"' if lvl == "f" else ""
            fill = c["surface2"] if lvl != "f" else c["surface"]
            cid = s.uid("chip")
            g = [f'<g class="rise" style="{d(dl)}">',
                 f'<rect x="{x}" y="{y + 1}" width="{tw:.1f}" height="30" rx="8" fill="{fill}" stroke="{stroke}"'
                 f'{dash} stroke-opacity="{.75 if lvl == "a" else 1}"/>']
            tx = x + 14
            if lvl in ("a", "i"):
                g.append(marker(s, x + 15, y + 16, lvl))
                tx = x + 27
            g.append(s.text(tx, y + 21, name, "G5", 13.5, "ink" if lvl != "f" else "subtle", ls=-0.1))
            if lvl == "a":  # light sweep across advanced chips
                s.defs.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y + 1}" width="{tw:.1f}" height="30" rx="8"/></clipPath>')
                sh = s.uid("sh")
                s.css.append(f"@keyframes {sh}{{0%{{transform:translateX(-60px)}}30%,100%{{transform:translateX({tw + 60:.0f}px)}}}}"
                             f".{sh}{{animation:{sh} 6s ease-in-out {2 + (r * 7 + k) * .35:.2f}s infinite;transform:translateX(-60px)}}")
                gid = s.uid("shg")
                s.defs.append(f'<linearGradient id="{gid}"><stop offset="0" stop-color="{c["accent"]}" stop-opacity="0"/>'
                              f'<stop offset=".5" stop-color="{c["accent"]}" stop-opacity=".22"/><stop offset="1" stop-color="{c["accent"]}" stop-opacity="0"/></linearGradient>')
                g.append(f'<g clip-path="url(#{cid})"><rect class="{sh} loop" x="{x}" y="{y + 1}" width="50" height="30" fill="url(#{gid})"/></g>')
            g.append("</g>")
            s.add("".join(g))
            x += tw + 8
    return s


def marker(s: Svg, cx: float, cy: float, kind: str, cls: str = "", style: str = "") -> str:
    c = s.c
    a = (f' class="{cls}"' if cls else "") + (f' style="{style}"' if style else "")
    if kind == "a":
        return f'<circle{a} cx="{cx}" cy="{cy}" r="4" fill="{c["accent"]}"/>'
    if kind == "i":
        return (f'<g{a}><circle cx="{cx}" cy="{cy}" r="3.6" fill="none" stroke="{c["accent"]}" stroke-width="1.2"/>'
                f'<path d="M{cx} {cy - 3.6}a3.6 3.6 0 0 1 0 7.2z" fill="{c["accent"]}"/></g>')
    return f'<circle{a} cx="{cx}" cy="{cy}" r="3.6" fill="none" stroke="{c["subtle"]}" stroke-dasharray="2 1.6"/>'


# ---------------------------------------------------------------- timeline

def timeline(theme: str) -> Svg:
    s = Svg("timeline", 372, theme, "Experience timeline: Startups and freelance 2017–2020, Alvan Digital Marketing 2021–2022, Senior Front-End Developer at MCI 2022–2026")
    c = s.c
    s.frame()
    s.header("EXPERIENCE", "Nine years, one craft")
    y0, y1 = 2014.0, 2027.0
    L, R = 40, W - 40

    def X(yr: float) -> float:
        return L + (yr - y0) / (y1 - y0) * (R - L)

    top, base = 106, 318
    for yr in range(2014, 2028):
        x = X(yr)
        s.add(f'<path class="fade" style="{d(.2)}" d="M{x:.1f} {top}V{base}" stroke="{c["hair"]}" stroke-dasharray="{"" if yr % 2 == 0 else "2 4"}"/>')
        if yr < 2027:
            s.t(x + 4, base + 20, str(yr), "JB4", 10.5, "tert", cls="fade", style=d(.25))
    lanes = [
        ("B.Sc. Electrical Engineering, Electronics", "Elm-o-Farhang University · 2014 – 2020", 2014.0, 2020.6, "edu"),
        ("Front-End Developer · Startups & freelance", "Sep 2017 – Dec 2020", 2017.67, 2020.95, "n"),
        ("Front-End Developer · Alvan Digital Marketing", "Apr 2021 – Mar 2022", 2021.25, 2022.2, "n"),
        ("Senior Front-End Developer · MCI", "May 2022 – Sep 2026", 2022.33, 2026.7, "a"),
    ]
    for i, (title, sub, a, b, kind) in enumerate(lanes):
        y = top + 14 + i * 50
        x0, x1 = X(a), X(b)
        dl = .4 + i * .25
        if kind == "edu":
            bar = f'<rect class="grow" style="{d(dl)}" x="{x0:.1f}" y="{y + 18}" width="{x1 - x0:.1f}" height="6" rx="3" fill="none" stroke="{c["tert"]}" stroke-dasharray="3 3"/>'
        else:
            fill = c["accent"] if kind == "a" else c["hair2"]
            bar = f'<rect class="grow" style="{d(dl)}" x="{x0:.1f}" y="{y + 16}" width="{x1 - x0:.1f}" height="10" rx="5" fill="{fill}"/>'
        s.add(bar)
        tw = measure(title, "G5", 13.5, -0.1)
        tx = x0 if x0 + tw + 12 + measure(sub, "JB4", 10.5) < R else x1 - tw - measure(sub, "JB4", 10.5) - 12
        s.t(tx, y + 8, title, "G5", 13.5, "ink" if kind != "edu" else "muted", ls=-0.1, cls="rise", style=d(dl + .3))
        s.t(tx + tw + 12, y + 8, sub, "JB4", 10.5, "subtle", cls="rise", style=d(dl + .35))
    # project milestones on the MCI lane
    my = top + 14 + 3 * 50 + 21
    for i, (yr, lab) in enumerate([(2022.55, "ALV · SDM"), (2024.4, "iPanel")]):
        x = X(yr)
        dl = 1.8 + i * .2
        s.add(f'<g class="rise" style="{d(dl)}"><rect x="{x - 5:.1f}" y="{my - 5}" width="10" height="10" rx="2" '
              f'transform="rotate(45 {x:.1f} {my})" fill="{c["surface"]}" stroke="{c["accent"]}" stroke-width="1.5"/>'
              f'{s.text(x, my + 26, lab, "JB5", 10.5, "accent", anchor="middle")}</g>')
    # sweeping playhead
    ph = s.uid("ph")
    s.css.append(f"@keyframes {ph}{{0%{{transform:translateX(0);opacity:0}}8%{{opacity:1}}85%{{opacity:1}}100%{{transform:translateX({R - L}px);opacity:0}}}}"
                 f".{ph}{{animation:{ph} 3.2s cubic-bezier(.45,0,.3,1) .4s forwards;opacity:0}}")
    s.add(f'<g class="{ph}"><path d="M{L} {top - 4}V{base}" stroke="{c["accent"]}" stroke-width="1.5"/>'
          f'<circle cx="{L}" cy="{top - 4}" r="3.5" fill="{c["accent"]}"/></g>')
    return s


# ---------------------------------------------------------------- projects

PROJECTS = [
    ("iPanel", "2024", "Server & IP management",
     "Monitor and manage servers and service IPs, including restarts and access control. On it from the first line of code.",
     "Vue 3 · Quasar · Pinia · Keycloak"),
    ("ALV", "2022", "Alarm manager",
     "Collects alarms from many services so operators can view, classify and act on them, and turn them into tickets.",
     "Vue · Vuetify · AG Grid · Pinia"),
    ("SDM", "2022", "Service desk management",
     "The team's core legacy system for operator ticketing and change requests. Owned its upkeep and UX improvements.",
     "jQuery · Bootstrap · AdminLTE · JSP"),
]


def projects(theme: str) -> Svg:
    s = Svg("projects", 428, theme, "Key projects at MCI: iPanel server and IP management (2024), ALV alarm manager (2022), SDM service desk management (2022)")
    c = s.c
    s.frame()
    s.header("KEY PROJECTS · MCI", "Built from the first line of code")
    cw, gap, top, ch = 256, 16, 104, 300
    for i, (name, yr, sub, desc, stack) in enumerate(PROJECTS):
        x = 40 + i * (cw + gap)
        dl = .3 + i * .15
        s.add(f'<g class="rise" style="{d(dl)}">')
        s.add(f'<rect x="{x}" y="{top}" width="{cw}" height="{ch}" rx="12" fill="{c["surface2"]}" stroke="{c["hair"]}"/>')
        s.add(f'<path d="M{x} {top + 112}h{cw}" stroke="{c["hair"]}"/>')
        [illus_ipanel, illus_alv, illus_sdm][i](s, x, top, cw)
        s.t(x + 18, top + 142, name, "G6", 18, "ink", ls=-0.4)
        s.t(x + cw - 18, top + 142, yr, "JB4", 11, "subtle", anchor="end")
        s.t(x + 18, top + 162, sub, "G5", 12.5, "accent", ls=-0.1)
        for k, line in enumerate(wrap(desc, "G4", 12.5, cw - 36)):
            s.t(x + 18, top + 186 + k * 18, line, "G4", 12.5, "muted", ls=-0.05)
        s.add(f'<path d="M{x + 18} {top + ch - 36}h{cw - 36}" stroke="{c["hair"]}"/>')
        s.t(x + 18, top + ch - 16, stack, "JB4", 10.5, "subtle")
        s.add("</g>")
    return s


def illus_ipanel(s: Svg, x: float, y: float, w: float) -> None:
    c = s.c
    cols, rows_, tw, th, g = 7, 3, 26, 22, 6
    ox = x + (w - (cols * tw + (cols - 1) * g)) / 2
    oy = y + 18
    special = (4, 1)
    for r in range(rows_):
        for k in range(cols):
            tx, ty = ox + k * (tw + g), oy + r * (th + g)
            s.add(f'<rect x="{tx:.1f}" y="{ty}" width="{tw}" height="{th}" rx="5" fill="{c["surface"]}" stroke="{c["hair2"]}"/>')
            s.add(f'<path d="M{tx + 6:.1f} {ty + 8}h10M{tx + 6:.1f} {ty + 13}h7" stroke="{c["hair2"]}" stroke-width="1.6" stroke-linecap="round"/>')
            if (k, r) == special:
                rs = s.uid("rs")
                s.css.append(f"@keyframes {rs}{{0%,35%{{fill:{c['accent']}}}40%,70%{{fill:{c['orange']}}}75%,100%{{fill:{c['accent']}}}}}"
                             f"@keyframes {rs}s{{0%,38%{{opacity:0}}42%,72%{{opacity:1}}76%,100%{{opacity:0}}}}"
                             f".{rs}{{animation:{rs} 5s linear infinite}}.{rs}s{{opacity:0;animation:{rs}s 5s linear infinite}}")
                s.add(f'<circle class="{rs} loop" cx="{tx + tw - 6:.1f}" cy="{ty + 7}" r="2.6" fill="{c["accent"]}"/>')
                s.add(f'<g class="{rs}s loop"><circle class="spin" cx="{tx + tw / 2:.1f}" cy="{ty + th / 2}" r="7" fill="none" '
                      f'stroke="{c["orange"]}" stroke-width="1.6" stroke-dasharray="26 18" stroke-linecap="round"/></g>')
            else:
                s.add(f'<circle class="pulse" style="animation-delay:{(k * 3 + r * 5) % 11 * .21:.2f}s" cx="{tx + tw - 6:.1f}" cy="{ty + 7}" '
                      f'r="2.6" fill="{c["accent"]}"/>')


def illus_alv(s: Svg, x: float, y: float, w: float) -> None:
    c = s.c
    srcs = [(x + 30, y + 26), (x + 30, y + 56), (x + 30, y + 86)]
    hub = (x + 130, y + 56)
    for i, (sx, sy) in enumerate(srcs):
        path = f"M{sx + 8} {sy} C{sx + 50} {sy} {hub[0] - 50} {hub[1]} {hub[0] - 18} {hub[1]}"
        s.add(f'<path d="{path}" fill="none" stroke="{c["hair2"]}" stroke-dasharray="3 4"/>')
        s.add(f'<circle cx="{sx}" cy="{sy}" r="7" fill="{c["surface"]}" stroke="{c["hair2"]}"/>')
        s.add(f'<circle cx="{sx}" cy="{sy}" r="2.6" fill="{c[["red", "orange", "yellow"][i]]}"/>')
        for j in range(2):
            s.add(f'<circle r="2.8" fill="{c[["red", "orange", "yellow"][i]]}"><animateMotion dur="2.2s" begin="{-(i * .7 + j * 1.1):.2f}s" '
                  f'repeatCount="indefinite" path="{path}" keyPoints="0;1" keyTimes="0;1" calcMode="spline" keySplines=".4 0 .6 1"/>'
                  f'<animate attributeName="opacity" dur="2.2s" begin="{-(i * .7 + j * 1.1):.2f}s" repeatCount="indefinite" values="0;1;1;0" keyTimes="0;.1;.85;1"/></circle>')
    s.add(f'<rect x="{hub[0] - 18}" y="{hub[1] - 18}" width="36" height="36" rx="9" fill="{c["surface"]}" stroke="{c["accent"]}" stroke-opacity=".7"/>')
    s.add(f'<path d="M{hub[0] - 8} {hub[1] - 2}h16l-4 7h-8z M{hub[0] - 8} {hub[1] - 2}l3-7h10l3 7" fill="none" stroke="{c["accent"]}" stroke-width="1.5" stroke-linejoin="round"/>')
    # ticket sliding out
    tk = s.uid("tk")
    tx = x + 168
    s.css.append(f"@keyframes {tk}{{0%,20%{{transform:translateX(-24px);opacity:0}}35%,80%{{transform:none;opacity:1}}95%,100%{{transform:translateX(8px);opacity:0}}}}"
                 f".{tk}{{animation:{tk} 3.3s cubic-bezier(.3,.7,.2,1) infinite;opacity:0}}")
    s.add(f'<path d="M{hub[0] + 18} {hub[1]}H{tx - 4}" stroke="{c["accent"]}" stroke-opacity=".5" stroke-dasharray="2 3"/>')
    s.add(f'<g class="{tk} loop"><rect x="{tx}" y="{hub[1] - 22}" width="70" height="44" rx="7" fill="{c["surface"]}" stroke="{c["hair2"]}"/>'
          f'{s.text(tx + 9, hub[1] - 6, "TCK", "JB5", 9.5, "accent", ls=1)}'
          f'<path d="M{tx + 9} {hub[1] + 5}h44M{tx + 9} {hub[1] + 12}h30" stroke="{c["hair2"]}" stroke-width="2" stroke-linecap="round"/></g>')


def illus_sdm(s: Svg, x: float, y: float, w: float) -> None:
    c = s.c
    steps = ["CR", "review", "done"]
    ys = y + 40
    xs = [x + 34, x + 128, x + 222]
    track = f"M{xs[0]} {ys} H{xs[2]}"
    s.add(f'<path d="{track}" stroke="{c["hair2"]}" stroke-width="2"/>')
    T = 4.5
    s.add(f'<circle r="4" fill="{c["accent"]}"><animateMotion dur="{T}s" repeatCount="indefinite" path="{track}" '
          f'keyPoints="0;0;.5;.5;1;1" keyTimes="0;.12;.4;.52;.8;1" calcMode="linear"/></circle>')
    for i, (cx, lab) in enumerate(zip(xs, steps)):
        hi = s.uid("hi")
        at = [0.05, .45, .85][i]
        s.css.append(f"@keyframes {hi}{{0%,{at * 100 - 4:.0f}%{{stroke:{c['hair2']}}}{at * 100:.0f}%,{min(99, at * 100 + 12):.0f}%{{stroke:{c['accent']}}}{min(100, at * 100 + 18):.0f}%,100%{{stroke:{c['hair2']}}}}}"
                     f".{hi}{{animation:{hi} {T}s linear infinite}}")
        lw = measure(lab, "JB5", 10.5) + 18
        s.add(f'<rect class="{hi} loop" x="{cx - lw / 2:.1f}" y="{ys - 12}" width="{lw:.1f}" height="24" rx="12" fill="{c["surface"]}" stroke="{c["hair2"]}" stroke-width="1.3"/>')
        s.t(cx, ys + 4, lab, "JB5", 10.5, "muted", anchor="middle")
    # legacy table being refreshed
    tx0, ty0, tw0 = x + 22, y + 66, w - 44
    for r in range(3):
        ry = ty0 + r * 12
        s.add(f'<rect x="{tx0}" y="{ry}" width="{tw0}" height="9" rx="2" fill="{c["surface"]}" stroke="{c["hair"]}"/>')
        s.add(f'<path d="M{tx0 + 6} {ry + 4.5}h{30 + r * 9}M{tx0 + 70} {ry + 4.5}h{50 - r * 8}M{tx0 + 150} {ry + 4.5}h24" stroke="{c["hair2"]}" stroke-width="2" stroke-linecap="round"/>')
    sw = s.uid("sweep")
    s.css.append(f"@keyframes {sw}{{0%{{transform:translateX(0);opacity:0}}10%{{opacity:1}}90%{{opacity:1}}100%{{transform:translateX({tw0 - 30}px);opacity:0}}}}"
                 f".{sw}{{animation:{sw} 4.5s ease-in-out infinite;opacity:0}}")
    gid = s.uid("swg")
    s.defs.append(f'<linearGradient id="{gid}"><stop offset="0" stop-color="{c["accent"]}" stop-opacity="0"/><stop offset="1" stop-color="{c["accent"]}" stop-opacity=".35"/></linearGradient>')
    s.add(f'<rect class="{sw} loop" x="{tx0}" y="{ty0 - 2}" width="30" height="37" fill="url(#{gid})"/>')


# ---------------------------------------------------------------- references

QUOTES = [
    ("Very strong technical knowledge, work quality and problem-solving. A highly skilled front-end developer who consistently delivered high-quality output.",
     "Elham Salehi", "Back-End Engineer · MCI, 2022 – 2026"),
    ("Highly professional. Always delivered tasks with minimal bugs and stays up to date with the latest technologies. A reliable colleague.",
     "Shahrouz Farhad", "Back-End Engineer (PHP / Laravel) · 5 years together"),
]


def references(theme: str) -> Svg:
    s = Svg("references", 300, theme, "What teammates say: references from two back-end engineers")
    c = s.c
    s.frame()
    s.header("WHAT TEAMMATES SAY", "Quality people notice")
    cw, top, ch = 392, 104, 170
    for i, (q, name, role) in enumerate(QUOTES):
        x = 40 + i * (cw + 16)
        dl = .3 + i * .2
        s.add(f'<g class="rise" style="{d(dl)}">')
        s.add(f'<rect x="{x}" y="{top}" width="{cw}" height="{ch}" rx="12" fill="{c["surface2"]}" stroke="{c["hair"]}"/>')
        s.t(x + 22, top + 46, "“", "G6", 46, "accent")
        for k, line in enumerate(wrap(q, "G4", 14, cw - 74)):
            s.t(x + 52, top + 32 + k * 21, line, "G4", 14, "muted", ls=-0.1)
        s.add(f'<circle cx="{x + 34}" cy="{top + ch - 30}" r="13" fill="{c["surface3"]}" stroke="{c["hair2"]}"/>')
        initials = "".join(p[0] for p in name.split()[:2])
        s.t(x + 34, top + ch - 26, initials, "G6", 10.5, "accent", anchor="middle")
        s.t(x + 56, top + ch - 34, name, "G5", 13, "ink", ls=-0.1)
        s.t(x + 56, top + ch - 18, role, "JB4", 10.5, "subtle")
        s.add("</g>")
    return s


# ---------------------------------------------------------------- contact

def contact(theme: str) -> Svg:
    s = Svg("contact", 168, theme, "Contact Elham Jafari: ejafari27@gmail.com")
    c = s.c
    s.frame()
    s.t(40, 64, "Let’s build something reliable.", "G6", 28, "ink", ls=-0.8, cls="rise")
    s.t(40, 96, "Tehran, Iran · Persian (native) · English (upper-intermediate)", "G4", 14.5, "muted", cls="rise", style=d(.15))
    s.t(40, 126, "Vue.js · dashboards · legacy modernization · long-term ownership", "JB4", 11.5, "subtle", cls="rise", style=d(.25))
    label = "ejafari27@gmail.com"
    bw = measure(label, "G5", 15, -0.1) + 64
    bx, by, bh = W - 40 - bw, 62, 46
    ring = s.uid("ring")
    s.css.append(f"@keyframes {ring}{{0%{{opacity:.55;transform:scale(1)}}100%{{opacity:0;transform:scale(1.18,1.5)}}}}"
                 f".{ring}{{transform-box:fill-box;transform-origin:50% 50%;animation:{ring} 2.6s cubic-bezier(.2,.6,.3,1) 1s infinite;opacity:0}}")
    s.add(f'<rect class="{ring} loop" x="{bx}" y="{by}" width="{bw:.1f}" height="{bh}" rx="10" fill="none" stroke="{c["accent"]}"/>')
    s.add(f'<g class="rise" style="{d(.35)}"><rect x="{bx}" y="{by}" width="{bw:.1f}" height="{bh}" rx="10" fill="{c["accent"]}"/>'
          f'{s.text(bx + 22, by + 29, label, "G5", 15, "on_accent", ls=-0.1)}')
    ax = bx + bw - 30
    s.add(f'<path d="M{ax} {by + 23}h12m-5-5 5 5-5 5" fill="none" stroke="{c["on_accent"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></g>')
    return s


# ---------------------------------------------------------------- main

CARDS = [hero, toolbox, timeline, projects, references, contact]

if __name__ == "__main__":
    for theme in THEMES:
        out = ROOT / "assets" / theme
        out.mkdir(parents=True, exist_ok=True)
        for fn in CARDS:
            svg = fn(theme)
            data = svg.render()
            (out / f"{svg.name}.svg").write_text(data, encoding="utf-8")
            print(f"{theme}/{svg.name}.svg  {len(data) / 1024:.0f} KB")
