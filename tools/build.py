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
        red="#eb5757", orange="#f2994a", yellow="#f2c94c", blue="#5e9bd2", teal="#2dd4bf", dot="#2a2c31",
        glow=0.16,
    ),
    "light": dict(
        bg="#ffffff", surface="#ffffff", surface2="#f6f7f7", surface3="#eef0f1",
        hair="#e4e6e9", hair2="#d3d6db", ink="#0b0c0d", muted="#33373d", subtle="#5f646c",
        tert="#8a8f98", accent="#047857", accent2="#10a874", on_accent="#ffffff",
        red="#d64545", orange="#d9822b", yellow="#c99a06", blue="#3b78b8", teal="#14b8a6", dot="#dfe2e6",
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

    def glow_border(self, dur: float = 9) -> None:
        """A light that travels around the card edge."""
        c, gid = self.c, self.uid("gb")
        cx, cy = W / 2, self.h / 2
        self.defs.append(
            f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0">'
            f'<stop offset="0" stop-color="{c["accent"]}" stop-opacity="0"/>'
            f'<stop offset=".45" stop-color="{c["accent"]}" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{c["accent2"]}" stop-opacity=".95"/>'
            f'<stop offset=".55" stop-color="{c["accent"]}" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="{c["accent"]}" stop-opacity="0"/>'
            f'<animateTransform attributeName="gradientTransform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" '
            f'dur="{dur}s" repeatCount="indefinite"/></linearGradient>')
        self.add(f'<rect x=".75" y=".75" width="{W - 1.5}" height="{self.h - 1.5}" rx="16" fill="none" stroke="url(#{gid})" stroke-width="1.5"/>')

    def aurora(self, blobs: list[tuple[float, float, float, str, float]]) -> None:
        """Soft drifting colour fields, clipped to the card."""
        c = self.c
        fid, cid = self.uid("blur"), self.uid("cardclip")
        self.defs.append(f'<filter id="{fid}" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="46"/></filter>'
                         f'<clipPath id="{cid}"><rect x="1" y="1" width="{W - 2}" height="{self.h - 2}" rx="15"/></clipPath>')
        g = [f'<g clip-path="url(#{cid})"><g filter="url(#{fid})">']
        for i, (x, y, r, colr, dx) in enumerate(blobs):
            an = self.uid("drift")
            self.css.append(f"@keyframes {an}{{0%{{transform:translate(0,0) scale(1)}}50%{{transform:translate({dx}px,{-dx * .45:.0f}px) scale(1.18)}}"
                            f"100%{{transform:translate(0,0) scale(1)}}}}.{an}{{transform-box:fill-box;transform-origin:50% 50%;"
                            f"animation:{an} {11 + i * 3}s ease-in-out infinite}}")
            g.append(f'<circle class="{an} loop" cx="{x}" cy="{y}" r="{r}" fill="{c.get(colr, colr)}" fill-opacity="{c["glow"] * 1.6:.2f}"/>')
        g.append("</g></g>")
        self.add("".join(g))

    def roll(self, x: float, y: float, final: int, size: float, suffix: str = "", delay: float = 0, fill: str = "ink") -> float:
        """A digit that rolls up from 0 to its value. Returns the drawn width."""
        lh = size * 1.12
        dw = measure("0", "G6", size, -1)
        cid, an = self.uid("rollc"), self.uid("roll")
        self.defs.append(f'<clipPath id="{cid}"><rect x="{x - 2}" y="{y - size * .9:.1f}" width="{dw + 6:.1f}" height="{size * 1.1:.1f}"/></clipPath>')
        self.css.append(f"@keyframes {an}{{to{{transform:translateY({-final * lh:.1f}px)}}}}"
                        f".{an}{{animation:{an} 1.8s cubic-bezier(.16,.84,.24,1) {delay:.2f}s forwards}}"
                        f"@media (prefers-reduced-motion:reduce){{.{an}{{animation:none!important;transform:translateY({-final * lh:.1f}px)}}}}")
        digits = "".join(self.text(x, y + k * lh, str(k), "G6", size, fill, ls=-1) for k in range(final + 1))
        self.add(f'<g clip-path="url(#{cid})"><g class="{an}">{digits}</g></g>')
        w = dw
        if suffix:
            self.t(x + dw + 1, y, suffix, "G6", size, "accent", ls=-1, cls="fade", style=d(delay + 1.2))
            w += measure(suffix, "G6", size, -1) + 1
        return w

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
    "4 years at MCI, OSS/BSS tools",
    "built iPanel & ALV from line one",
    "Vue 3 · Nuxt · Pinia · Quasar",
    "dashboards operators rely on",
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


def shimmer_text(s: Svg, x: float, y: float, text: str, font: str, size: float, ls: float, delay: float) -> None:
    """Text with a light band that sweeps across it every few seconds."""
    c = s.c
    w = measure(text, font, size, ls)
    gid = s.uid("nameg")
    s.defs.append(
        f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x}" y1="0" x2="{x + w}" y2="0">'
        f'<stop offset="0" stop-color="{c["ink"]}"/><stop offset=".38" stop-color="{c["ink"]}"/>'
        f'<stop offset=".5" stop-color="{c["accent2"]}"/><stop offset=".62" stop-color="{c["ink"]}"/>'
        f'<stop offset="1" stop-color="{c["ink"]}"/>'
        f'<animateTransform attributeName="gradientTransform" type="translate" values="{-w * 1.2:.0f} 0;{w * 1.2:.0f} 0;{w * 1.2:.0f} 0" '
        f'keyTimes="0;.45;1" dur="6s" begin="{delay}s" repeatCount="indefinite"/></linearGradient>')
    s.add(s.text(x, y, text, font, size, f"url(#{gid})", ls=ls, cls="rise", style=d(delay - 1.4)))


def hero(theme: str) -> Svg:
    s = Svg("hero", 436, theme, "Elham Jafari, Senior Front-End Developer, MCI 2022 to 2026: Vue.js, operator dashboards, enterprise platforms")
    c = s.c
    s.frame()
    s.aurora([(700, 120, 120, "accent", 60), (820, 360, 110, "teal", -70), (560, 380, 90, "blue", 50), (90, 40, 70, "accent", 40)])
    pid, mid = s.uid("dots"), s.uid("mask")
    s.defs.append(f'<pattern id="{pid}" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{c["dot"]}"/></pattern>')
    s.defs.append(f'<radialGradient id="{mid}g" cx=".72" cy=".5" r=".55"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>'
                  f'<mask id="{mid}"><rect width="{W}" height="{s.h}" fill="url(#{mid}g)"/></mask>')
    s.add(f'<rect x="1" y="1" width="{W - 2}" height="{s.h - 2}" rx="15" fill="url(#{pid})" mask="url(#{mid})"/>')
    s.glow_border()

    # left column
    s.add(f'<circle class="pulse" cx="44.5" cy="60" r="4" fill="{c["accent"]}"/>')
    eb = "SENIOR FRONT-END DEVELOPER"
    s.t(56, 64, eb, "JB5", 11.5, "subtle", ls=1.6, cls="rise")
    ex = 56 + measure(eb, "JB5", 11.5, 1.6) + 10
    mw = measure("MCI 2022–2026", "JB5", 10.5, .6) + 16
    s.add(f'<g class="rise" style="{d(.1)}"><rect x="{ex:.1f}" y="51" width="{mw:.1f}" height="18" rx="9" fill="{c["accent"]}" fill-opacity=".13" '
          f'stroke="{c["accent"]}" stroke-opacity=".45"/>{s.text(ex + 8, 64, "MCI 2022–2026", "JB5", 10.5, "accent", ls=.6)}</g>')
    shimmer_text(s, 38, 132, "Elham Jafari", "G6", 56, -2.4, 1.6)
    gt = measure("> ", "JB4", 17)
    s.add(s.text(40, 176, ">", "JB4", 17, "accent", cls="rise", style=d(.3)))
    typing(s, 40 + gt, 176, 17)
    for i, line in enumerate([
        "9 years building and maintaining web applications;",
        "the last four on the enterprise operations platforms",
        "MCI's support teams use every day.",
    ]):
        s.t(40, 218 + i * 23, line, "G4", 15.5, "muted", ls=-0.1, cls="rise", style=d(.45 + i * .08))
    x = 40
    stats = [(9, "+", "years shipping"), (3, "", "MCI platforms owned"), (4, "+", "years at MCI")]
    for i, (n, suf, lab) in enumerate(stats):
        dl = .8 + i * .18
        nw = s.roll(x, 330, n, 32, suf, dl)
        s.t(x, 352, lab, "JB4", 11, "subtle", cls="rise", style=d(dl + .05))
        wlab = max(measure(lab, "JB4", 11), nw)
        if i < len(stats) - 1:
            s.add(f'<rect class="fade" style="{d(dl)}" x="{x + wlab + 18:.1f}" y="304" width="1" height="52" fill="{c["hair2"]}"/>')
        x += wlab + 37
    x = 40
    for i, tag in enumerate(["Vue 3", "Nuxt", "Pinia", "Quasar", "Vuetify", "AG Grid"]):
        tw = measure(tag, "JB4", 11.5) + 18
        s.add(f'<g class="rise" style="{d(1.2 + i * .07)}"><rect x="{x:.1f}" y="378" width="{tw:.1f}" height="24" rx="6" '
              f'fill="{c["surface2"]}" stroke="{c["hair2"]}"/>{s.text(x + 9, 394, tag, "JB4", 11.5, "muted")}</g>')
        x += tw + 7

    # right: live product panel (alarm manager mock)
    X, Y, PW, PH = 492, 36, 354, 364
    s.add(f'<g class="rise" style="{d(.35)}">')
    s.add(f'<rect x="{X}" y="{Y}" width="{PW}" height="{PH}" rx="12" fill="{c["surface2"]}" fill-opacity=".92" stroke="{c["hair2"]}"/>')
    s.add(f'<path d="M{X + 12} {Y + .5}h{PW - 24}" stroke="#ffffff" stroke-opacity="{.12 if theme == "dark" else 0}"/>')
    s.add(f'<path d="M{X} {Y + 36}h{PW}" stroke="{c["hair"]}"/>')
    for k in range(3):
        s.add(f'<circle cx="{X + 18 + k * 13}" cy="{Y + 18}" r="4" fill="{c["hair2"]}"/>')
    s.t(X + 66, Y + 22, "mci · alv / alarms", "JB4", 11.5, "subtle")
    lw = measure("live", "JB5", 10.5)
    s.add(f'<rect x="{X + PW - lw - 38}" y="{Y + 9}" width="{lw + 26}" height="18" rx="9" fill="{c["accent"]}" fill-opacity=".12"/>')
    s.add(f'<circle class="pulse" cx="{X + PW - lw - 28}" cy="{Y + 18}" r="3" fill="{c["accent"]}"/>')
    s.t(X + PW - lw - 20, Y + 22, "live", "JB5", 10.5, "accent")
    # KPI tiles whose numbers keep ticking
    kpis = [("open", ["128", "131", "126"], "ink"), ("critical", ["7", "8", "6"], "red"), ("→ tickets", ["42", "43", "45"], "accent")]
    kw = (PW - 32 - 16) / 3
    tick = s.uid("tick")
    kfs = ["0%,31%{opacity:1}35%,96%{opacity:0}100%{opacity:1}",
           "0%,31%{opacity:0}35%,64%{opacity:1}68%,100%{opacity:0}",
           "0%,64%{opacity:0}68%,96%{opacity:1}100%{opacity:0}"]
    for j, kf in enumerate(kfs):
        s.css.append(f"@keyframes {tick}{j}{{{kf}}}.{tick}{j}{{animation:{tick}{j} 9s ease-in-out 2s infinite;opacity:{1 if j == 0 else 0}}}")
    for i, (lab, vals3, colr) in enumerate(kpis):
        kx = X + 16 + i * (kw + 8)
        s.add(f'<rect x="{kx:.1f}" y="{Y + 50}" width="{kw:.1f}" height="50" rx="8" fill="{c["surface"]}" stroke="{c["hair"]}"/>')
        s.t(kx + 11, Y + 67, lab, "JB4", 10, "subtle")
        for j, v in enumerate(vals3):
            s.t(kx + 11, Y + 89, v, "G6", 18, colr, ls=-0.4, cls=f"{tick}{j} loop")
    # sparkline that keeps scrolling
    random.seed(7)
    cx0, cy0, cw, ch = X + 16, Y + 114, PW - 32, 58
    n = 24
    vals, v = [], .5
    for _ in range(n):
        v = min(.9, max(.15, v + random.uniform(-.18, .18)))
        vals.append(v)
    vals[-1] = vals[0]
    series = vals + vals[1:]
    step = cw / (n - 1)
    pts = [(cx0 + i * step, cy0 + ch - vv * ch) for i, vv in enumerate(series)]
    line = "M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in pts)
    area = line + f" L{pts[-1][0]:.1f} {cy0 + ch} L{cx0} {cy0 + ch} Z"
    ag, cc, sc = s.uid("area"), s.uid("chartclip"), s.uid("scroll")
    s.defs.append(f'<linearGradient id="{ag}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c["accent"]}" stop-opacity=".30"/>'
                  f'<stop offset="1" stop-color="{c["accent"]}" stop-opacity="0"/></linearGradient>'
                  f'<clipPath id="{cc}"><rect x="{cx0}" y="{cy0 - 6}" width="{cw}" height="{ch + 8}"/></clipPath>')
    s.css.append(f"@keyframes {sc}{{to{{transform:translateX({-cw:.1f}px)}}}}.{sc}{{animation:{sc} 12s linear infinite}}")
    for gy in range(3):
        s.add(f'<path d="M{cx0} {cy0 + gy * ch / 2:.1f}h{cw}" stroke="{c["hair"]}" stroke-dasharray="2 4"/>')
    s.add(f'<g clip-path="url(#{cc})"><g class="fade" style="{d(.9)}"><g class="{sc} loop"><path d="{area}" fill="url(#{ag})"/>'
          f'<path d="{line}" fill="none" stroke="{c["accent"]}" stroke-width="1.8" stroke-linejoin="round"/></g></g></g>')
    # alarm list that keeps moving up, one row at a time
    rows = [("red", "ALV-2041", "Link down · bts-teh-118", "new"),
            ("orange", "ALV-2038", "CPU over 90% · node-07", "ack"),
            ("yellow", "ALV-2033", "Disk at 85% · db-02", "ack"),
            ("blue", "ALV-2029", "Latency spike · core-rtr", "ticket"),
            ("red", "ALV-2024", "Service restarted · ipanel", "ticket"),
            ("orange", "ALV-2019", "Packet loss · edge-sw-3", "new"),
            ("yellow", "ALV-2016", "Cert expires in 7d · sso", "ack")]
    ry0, rh, vis = Y + 190, 33, 5
    s.add(f'<path d="M{X} {ry0 - 6}h{PW}" stroke="{c["hair"]}"/>')
    lc, tk = s.uid("listclip"), s.uid("ticker")
    s.defs.append(f'<clipPath id="{lc}"><rect x="{X}" y="{ry0 - 4}" width="{PW}" height="{rh * vis + 2}"/></clipPath>')
    m = len(rows)
    kf = []
    for k in range(m + 1):
        p0 = k / m * 100
        kf.append(f"{p0:.2f}%{{transform:translateY({-k * rh}px)}}")
        if k < m:
            kf.append(f"{p0 + 100 / m * .8:.2f}%{{transform:translateY({-k * rh}px)}}")
    s.css.append(f"@keyframes {tk}{{{''.join(kf)}}}.{tk}{{animation:{tk} {m * 2.6:.1f}s cubic-bezier(.6,0,.3,1) 3s infinite}}")
    body = []
    for i, (sev, aid, title, st) in enumerate(rows + rows[:vis]):
        ry = ry0 + i * rh
        body.append(f'<rect x="{X + 16}" y="{ry + 8}" width="3" height="16" rx="1.5" fill="{c[sev]}"/>')
        body.append(s.text(X + 28, ry + 20.5, aid, "JB4", 10.5, "tert"))
        body.append(s.text(X + 94, ry + 20.5, title, "G4", 12.5, "ink", ls=-0.1))
        body.append(pill(s, X + PW - 16, ry + 16, st, "accent" if st == "ticket" else "subtle"))
        body.append(f'<path d="M{X + 16} {ry + rh}h{PW - 32}" stroke="{c["hair"]}" stroke-opacity=".6"/>')
    s.add(f'<g clip-path="url(#{lc})"><g class="fade" style="{d(1.1)}"><g class="{tk} loop">{"".join(body)}</g></g></g>')
    s.add("</g>")
    return s


# ---------------------------------------------------------------- MCI spotlight

MCI_POINTS = [
    "Built iPanel and ALV from the first line of code",
    "Owned upkeep of SDM, the core legacy system",
    "Ticketing dashboards for operator support teams",
    "UX improvements from operator feedback",
    "Production monitoring and issue resolution",
    "Java/Spring Boot and Laravel REST integrations",
]


def mci(theme: str) -> Svg:
    s = Svg("mci", 560, theme, "Spotlight on MCI, 2022 to 2026: built iPanel and ALV, owned SDM, operator dashboards on Vue 3 talking to Java Spring Boot and Laravel back ends")
    c = s.c
    s.frame()
    s.aurora([(760, 120, 130, "accent", -60), (520, 470, 110, "teal", 60), (140, 520, 90, "blue", 40)])
    s.glow_border(11)
    s.add(f'<circle class="pulse" cx="44.5" cy="40" r="4" fill="{c["accent"]}"/>')
    s.t(56, 44, "SPOTLIGHT · MCI · MAY 2022 – SEP 2026", "JB5", 11.5, "accent", ls=1.6, cls="rise")
    s.t(40, 80, "Four years building the tools", "G6", 30, "ink", ls=-0.9, cls="rise", style=d(.1))
    s.t(40, 116, "MCI's operators rely on", "G6", 30, "subtle", ls=-0.9, cls="rise", style=d(.2))
    s.t(40, 146, "Senior Front-End Developer · internal OSS/BSS support systems, Tehran", "JB4", 11.5, "subtle", cls="rise", style=d(.3))

    # impact list with check marks that draw in
    for i, ptxt in enumerate(MCI_POINTS):
        y = 188 + i * 34
        dl = .5 + i * .16
        s.add(f'<circle class="fade" style="{d(dl)}" cx="50" cy="{y - 5}" r="9" fill="{c["accent"]}" fill-opacity=".12" stroke="{c["accent"]}" stroke-opacity=".5"/>')
        s.add(f'<path class="draw" style="{d(dl + .15)};stroke-dasharray:14;stroke-dashoffset:14;animation-duration:.6s" '
              f'd="M45.5 {y - 5}l3 3 6-6.5" fill="none" stroke="{c["accent"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
        s.t(70, y, ptxt, "G4", 14, "muted", ls=-0.15, cls="rise", style=d(dl + .05))
    x = 40
    for i, tag in enumerate(["Vue 3", "Nuxt", "Pinia", "Quasar", "Vuetify", "AG Grid"]):
        tw = measure(tag, "JB4", 11) + 16
        s.add(f'<g class="rise" style="{d(1.5 + i * .06)}"><rect x="{x:.1f}" y="{392}" width="{tw:.1f}" height="22" rx="6" '
              f'fill="{c["surface2"]}" stroke="{c["hair2"]}"/>{s.text(x + 8, 407, tag, "JB4", 11, "muted")}</g>')
        x += tw + 6

    # architecture: operators → Vue apps → REST → back ends, with packets flowing
    def node(x, y, w, h, title, sub, accent=False, dl=0.0, dot=False):
        stroke = c["accent"] if accent else c["hair2"]
        g = (f'<g class="rise" style="{d(dl)}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{c["surface2"]}" '
             f'stroke="{stroke}" stroke-opacity="{.8 if accent else 1}"/>'
             + s.text(x + 12, y + h / 2 - 2, title, "G6", 13, "ink", ls=-0.2)
             + s.text(x + 12, y + h / 2 + 13, sub, "JB4", 9.5, "subtle"))
        if dot:
            g += f'<circle class="pulse" style="animation-delay:{dl:.2f}s" cx="{x + w - 12}" cy="{y + 12}" r="3" fill="{c["accent"]}"/>'
        return g + "</g>"

    ox, oy, ow, oh = 462, 255, 100, 58
    apps = [("iPanel", "Vue 3 · Quasar", 200), ("ALV", "Vue · Vuetify", 284), ("SDM", "jQuery · JSP", 368)]
    ax, aw, ah = 590, 104, 50
    bus = 726
    bx, bw, bh = 750, 96, 50
    backs = [("Keycloak", "auth · JWT", 200), ("Spring Boot", "Java", 284), ("Laravel", "PHP", 368)]
    # board behind the diagram
    s.add(f'<rect class="fade" style="{d(.2)}" x="448" y="164" width="412" height="268" rx="14" fill="{c["surface"]}" fill-opacity=".55" stroke="{c["hair"]}" stroke-dasharray="3 5"/>')
    s.t(462, 420, "HOW THE PIECES TALK", "JB5", 10, "tert", ls=1.4, cls="fade", style=d(.3))
    paths = []
    for _, _, cy in apps:
        p = f"M{ox + ow} {oy + oh / 2} C{ox + ow + 22} {oy + oh / 2} {ax - 22} {cy} {ax} {cy}"
        paths.append(p)
        s.add(f'<path class="fade" style="{d(.9)}" d="{p}" fill="none" stroke="{c["hair2"]}" stroke-width="1.3"/>')
    for _, _, cy in apps:
        s.add(f'<path class="fade" style="{d(1.0)}" d="M{ax + aw} {cy}H{bus}" stroke="{c["hair2"]}" stroke-width="1.3"/>')
    for _, _, cy in backs:
        s.add(f'<path class="fade" style="{d(1.1)}" d="M{bus} {cy}H{bx}" stroke="{c["hair2"]}" stroke-width="1.3"/>')
    s.add(f'<path class="grow" style="{d(1.0)};transform-origin:50% 0" d="M{bus} {apps[0][2]}V{apps[-1][2]}" stroke="{c["accent"]}" stroke-width="2" stroke-opacity=".7"/>')
    s.add(f'<g class="fade" style="{d(1.2)}"><rect x="{bus - 18}" y="{(apps[0][2] + apps[1][2]) / 2 - 9}" width="36" height="18" rx="9" fill="{c["surface"]}" stroke="{c["accent"]}" stroke-opacity=".6"/>'
          + s.text(bus, (apps[0][2] + apps[1][2]) / 2 + 4, "REST", "JB5", 9, "accent", anchor="middle") + "</g>")
    s.add(node(ox, oy, ow, oh, "Operators", "support teams", dl=.6))
    for i, (t, sub, cy) in enumerate(apps):
        s.add(node(ax, cy - ah / 2, aw, ah, t, sub, accent=True, dl=.75 + i * .1, dot=True))
    for i, (t, sub, cy) in enumerate(backs):
        s.add(node(bx, cy - bh / 2, bw, bh, t, sub, dl=1.0 + i * .1))
    # packets
    pk = []
    for i, p in enumerate(paths):
        for j in range(2):
            b = -(i * .9 + j * 1.6)
            pk.append(f'<circle r="3" fill="{c["accent"]}"><animateMotion dur="3.2s" begin="{b:.2f}s" repeatCount="indefinite" path="{p}"/>'
                      f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.85;1" dur="3.2s" begin="{b:.2f}s" repeatCount="indefinite"/></circle>')
    routes = [(0, 1), (1, 1), (2, 1), (0, 0), (1, 0), (1, 2), (2, 2)]
    for k, (ai, bi) in enumerate(routes):
        ya, yb = apps[ai][2], backs[bi][2]
        fwd = f"M{ax + aw} {ya} H{bus} V{yb} H{bx}"
        back = f"M{bx} {yb} H{bus} V{ya} H{ax + aw}"
        b = -(k * .7)
        pk.append(f'<circle r="2.6" fill="{c["accent2"]}"><animateMotion dur="2.6s" begin="{b:.2f}s" repeatCount="indefinite" path="{fwd}"/>'
                  f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.08;.9;1" dur="2.6s" begin="{b:.2f}s" repeatCount="indefinite"/></circle>')
        pk.append(f'<circle r="2.2" fill="{c["blue"]}"><animateMotion dur="2.6s" begin="{b - 1.3:.2f}s" repeatCount="indefinite" path="{back}"/>'
                  f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.08;.9;1" dur="2.6s" begin="{b - 1.3:.2f}s" repeatCount="indefinite"/></circle>')
    s.add(f'<g class="fade" style="{d(1.4)}">{"".join(pk)}</g>')

    # bottom strip: rolling counters
    s.add(f'<path class="fade" style="{d(.4)}" d="M40 444H{W - 40}" stroke="{c["hair"]}"/>')
    cols = [(3, "", "platforms built and owned", "iPanel · ALV · SDM"),
            (4, "+", "years on the team", "May 2022 – Sep 2026"),
            (2, "", "back-end stacks integrated", "Java/Spring Boot · Laravel")]
    colw = (W - 80) / 3
    for i, (n, suf, lab, sub) in enumerate(cols):
        x = 40 + i * colw
        dl = 1.6 + i * .2
        s.roll(x, 500, n, 40, suf, dl)
        s.t(x + 64, 484, lab, "G5", 13.5, "ink", ls=-0.15, cls="rise", style=d(dl + .1))
        s.t(x + 64, 503, sub, "JB4", 10.5, "subtle", cls="rise", style=d(dl + .15))
        if i:
            s.add(f'<rect class="fade" style="{d(dl)}" x="{x - 16:.1f}" y="464" width="1" height="50" fill="{c["hair2"]}"/>')
    s.t(40, 538, "OSS/BSS · ticketing · change requests · alarm handling · server & IP management", "JB4", 10.5, "tert", cls="fade", style=d(2.4))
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
            if kind == "a":
                bc, bs, bg = s.uid("barc"), s.uid("bars"), s.uid("barg")
                s.defs.append(f'<clipPath id="{bc}"><rect x="{x0:.1f}" y="{y + 16}" width="{x1 - x0:.1f}" height="10" rx="5"/></clipPath>'
                              f'<linearGradient id="{bg}"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/>'
                              f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
                s.css.append(f"@keyframes {bs}{{0%{{transform:translateX(-80px)}}55%,100%{{transform:translateX({x1 - x0 + 80:.0f}px)}}}}"
                             f".{bs}{{animation:{bs} 3.6s ease-in-out 2s infinite;transform:translateX(-80px)}}")
                bar += f'<g clip-path="url(#{bc})"><rect class="{bs} loop" x="{x0:.1f}" y="{y + 16}" width="70" height="10" fill="url(#{bg})"/></g>'
                bar += f'<rect class="pulse" x="{x0 - 3:.1f}" y="{y + 13}" width="{x1 - x0 + 6:.1f}" height="16" rx="8" fill="none" stroke="{c["accent"]}" stroke-opacity=".35"/>'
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
                 f".{ph}{{animation:{ph} 5s cubic-bezier(.45,0,.3,1) .4s infinite;opacity:0}}")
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
    s.header("KEY PROJECTS · MCI", "Built at MCI, from the first line of code")
    spot = s.uid("spot")
    s.css.append(f"@keyframes {spot}{{0%,100%{{opacity:0}}6%,28%{{opacity:1}}34%{{opacity:0}}}}"
                 f".{spot}{{opacity:0;animation:{spot} 9s ease-in-out infinite}}")
    cw, gap, top, ch = 256, 16, 104, 300
    for i, (name, yr, sub, desc, stack) in enumerate(PROJECTS):
        x = 40 + i * (cw + gap)
        dl = .3 + i * .15
        s.add(f'<g class="rise" style="{d(dl)}">')
        s.add(f'<rect x="{x}" y="{top}" width="{cw}" height="{ch}" rx="12" fill="{c["surface2"]}" stroke="{c["hair"]}"/>')
        s.add(f'<path d="M{x} {top + 112}h{cw}" stroke="{c["hair"]}"/>')
        s.add(f'<rect class="{spot} loop" style="animation-delay:{2 + i * 3}s" x="{x}" y="{top}" width="{cw}" height="{ch}" rx="12" '
              f'fill="{c["accent"]}" fill-opacity=".035" stroke="{c["accent"]}" stroke-opacity=".75"/>')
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
            s.add(f'<path d="M{tx + 6:.1f} {ty + 8}h10M{tx + 6:.1f} {ty + 13}h7" stroke="{c["hair2"]}" stroke-width="1.3" stroke-linecap="round" stroke-opacity=".9"/>')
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
    s.aurora([(760, 80, 90, "accent", -50), (300, 160, 80, "teal", 40)])
    s.glow_border(7)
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


# ---------------------------------------------------------------- shared v3 helpers

def rich_paragraph(s: Svg, x: float, y: float, width: float, segs: list[tuple[str, bool]], size: float, lh: float,
                   delay: float) -> float:
    """Wraps text with emphasised words (ink colour + an underline that draws in). Returns the next y."""
    c = s.c
    words: list[tuple[str, bool]] = []
    for text, emph in segs:
        for w in text.split():
            words.append((w, emph))
    sp = measure(" ", "G4", size)
    lines: list[list[tuple[str, bool]]] = [[]]
    cur = 0.0
    for w, emph in words:
        ww = measure(w, "G5" if emph else "G4", size, -0.1)
        if lines[-1] and cur + sp + ww > width:
            lines.append([])
            cur = 0.0
        cur += (sp if lines[-1] else 0) + ww
        lines[-1].append((w, emph))
    k = 0
    for li, line in enumerate(lines):
        yy = y + li * lh
        xx = x
        dl = delay + li * .07
        parts = []
        for wi, (w, emph) in enumerate(line):
            ww = measure(w, "G5" if emph else "G4", size, -0.1)
            if emph:
                parts.append(s.text(xx, yy, w, "G5", size, "ink", ls=-0.1))
                s.add(f'<rect class="grow" style="{d(1.2 + k * .12)}" x="{xx:.1f}" y="{yy + 4}" width="{ww + (sp if wi + 1 < len(line) and line[wi + 1][1] else 0):.1f}" '
                      f'height="2" rx="1" fill="{c["accent"]}" fill-opacity=".8"/>')
                k += 1
            else:
                parts.append(s.text(xx, yy, w, "G4", size, "muted", ls=-0.1))
            xx += ww + sp
        s.add(f'<g class="rise" style="{d(dl)}">{"".join(parts)}</g>')
    return y + len(lines) * lh


def code_typer(s: Svg, x: float, y0: float, lh: float, lines: list[list[tuple[str, str]]], size: float, T: float) -> None:
    """Types syntax-highlighted lines one after another, holds, then clears and starts again."""
    font = "JB4"
    cps = 0.028
    t = 0.6
    cursor: list[tuple[float, float, float]] = [(0.0, x, y0)]
    for i, segs in enumerate(lines):
        y = y0 + i * lh
        full = "".join(t_ for t_, _ in segs)
        n = len(full)
        pts = [(0.0, 0.0)]
        for k in range(1, n + 1):
            tk = t + k * cps
            wk = measure(full[:k], font, size)
            pts.append((tk, wk))
            cursor.append((tk, x + wk, y))
        if n == 0:
            cursor.append((t, x, y))
        t += n * cps + 0.12
        pts.append((T - 1.2, 0.0))
        cid = s.uid("cl")
        kt = ";".join(f"{a / T:.4f}" for a, _ in pts) + ";1"
        vals = ";".join(f"{v:.1f}" for _, v in pts) + ";0"
        s.defs.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y - size}" width="0" height="{lh}">'
                      f'<animate attributeName="width" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kt}" values="{vals}"/></rect></clipPath>')
        spans, xx = [], x
        for txt, colr in segs:
            if txt:
                spans.append(s.text(xx, y, txt, font, size, colr, style="white-space:pre", attrs=' xml:space="preserve"'))
                xx += measure(txt, font, size)
        s.add(f'<g clip-path="url(#{cid})">{"".join(spans)}</g>')
    cursor.append((T - 1.2, x, y0))
    cursor.sort()
    kt = ";".join(f"{a / T:.4f}" for a, _, _ in cursor) + ";1"
    xs = ";".join(f"{cx + 1:.1f}" for _, cx, _ in cursor) + f";{x + 1:.1f}"
    ys = ";".join(f"{cy - size + 2:.1f}" for _, _, cy in cursor) + f";{y0 - size + 2:.1f}"
    s.add(f'<rect class="blink" x="{x}" y="{y0 - size + 2}" width="7" height="{size + 3}" rx="1" fill="{s.c["accent"]}">'
          f'<animate attributeName="x" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kt}" values="{xs}"/>'
          f'<animate attributeName="y" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kt}" values="{ys}"/></rect>')


# ---------------------------------------------------------------- about

def about(theme: str) -> Svg:
    s = Svg("about", 404, theme, "About Elham: senior front-end developer, 9 years, last four at MCI building OSS/BSS support systems; built iPanel and ALV, owned SDM; Vue.js specialist")
    c = s.c
    s.frame()
    s.aurora([(120, 60, 110, "accent", 50), (700, 380, 120, "blue", -60), (860, 60, 80, "teal", -40)])
    s.glow_border(10)
    s.t(40, 44, "ABOUT", "JB5", 11.5, "accent", ls=1.6, cls="rise")
    s.t(40, 80, "Hi, I’m Elham", "G6", 30, "ink", ls=-1, cls="rise", style=d(.1))
    hw = measure("Hi, I’m Elham", "G6", 30, -1)
    wv = s.uid("wave")
    s.css.append(f"@keyframes {wv}{{0%,60%,100%{{transform:rotate(0)}}10%,30%{{transform:rotate(16deg)}}20%,40%{{transform:rotate(-8deg)}}}}"
                 f".{wv}{{transform-box:fill-box;transform-origin:20% 90%;animation:{wv} 2.8s ease-in-out 1s infinite}}")
    hx = 40 + hw + 12
    s.add(f'<g class="rise" style="{d(.2)}"><g class="{wv} loop"><path d="M{hx + 4} {78}c-3-6-2-13 2-17l7-8c2-2 5-1 5 1l-4 6 8-10c2-2 5-1 5 2l-7 9 9-9c2-2 5 0 4 2l-8 10 7-6c2-2 5 0 4 2l-9 11c-5 6-15 8-21 3z" '
          f'fill="{c["accent"]}" fill-opacity=".18" stroke="{c["accent"]}" stroke-width="1.6" stroke-linejoin="round"/></g></g>')
    y = rich_paragraph(s, 40, 120, 418, [
        ("Senior front-end developer with", False), ("9 years", True),
        ("of building and maintaining web applications. For the last four I was at", False), ("MCI,", True),
        ("building the OSS/BSS support systems its operators use every day: I built", False),
        ("iPanel", True), ("and", False), ("ALV", True), ("from the first line of code and owned the", False),
        ("SDM", True), ("legacy system.", False)], 14.5, 22, .3)
    rich_paragraph(s, 40, y + 14, 418, [
        ("I specialize in the", False), ("Vue.js", True),
        ("ecosystem: modernizing legacy systems, data-heavy dashboards, and Java/Spring Boot and Laravel back ends over REST."
         " Largely self-taught, I own products from first commit to long-term maintenance, known for", False),
        ("high-quality, low-bug", True), ("delivery.", False)], 14.5, 22, .7)

    # editor
    X, Y, EW, EH = 486, 32, 362, 340
    s.add(f'<g class="rise" style="{d(.3)}">')
    s.add(f'<rect x="{X}" y="{Y}" width="{EW}" height="{EH}" rx="12" fill="{c["surface2"]}" fill-opacity=".94" stroke="{c["hair2"]}"/>')
    s.add(f'<path d="M{X + 12} {Y + .5}h{EW - 24}" stroke="#fff" stroke-opacity="{.12 if theme == "dark" else 0}"/>')
    s.add(f'<path d="M{X} {Y + 36}h{EW}" stroke="{c["hair"]}"/>')
    for k in range(3):
        s.add(f'<circle cx="{X + 18 + k * 13}" cy="{Y + 18}" r="4" fill="{c["hair2"]}"/>')
    tabw = measure("Elham.vue", "JB4", 11) + 34
    s.add(f'<rect x="{X + 64}" y="{Y + 8}" width="{tabw:.1f}" height="28" rx="6" fill="{c["surface"]}" stroke="{c["hair"]}"/>'
          f'<path d="M{X + 75} {Y + 18}l5 8 5-8" fill="none" stroke="{c["accent"]}" stroke-width="1.6" stroke-linejoin="round"/>')
    s.t(X + 90, Y + 26, "Elham.vue", "JB4", 11, "muted")
    s.t(X + EW - 16, Y + 26, "vue · ts", "JB4", 10, "tert", anchor="end")
    kw, st, pr, cm, pu, nm = "blue", "accent", "muted", "tert", "subtle", "orange"
    code = [
        [("<", pu), ("script", kw), (" setup lang", pr), ("=", pu), ('"ts"', st), (">", pu)],
        [("import", kw), (" { reactive } ", pr), ("from", kw), (" 'vue'", st)],
        [],
        [("const", kw), (" elham ", pr), ("=", pu), (" reactive", "ink"), ("({", pu)],
        [("  role", pr), (": ", pu), ("'Senior Front-End Dev'", st), (",", pu)],
        [("  experience", pr), (": ", pu), ("9", nm), (", ", pu), ("// years", cm)],
        [("  lastTeam", pr), (": ", pu), ("'MCI · OSS/BSS'", st), (",", pu)],
        [("  builtFromScratch", pr), (": [", pu), ("'iPanel'", st), (", ", pu), ("'ALV'", st), ("],", pu)],
        [("  stack", pr), (": [", pu), ("'Vue 3'", st), (", ", pu), ("'Nuxt'", st), (", ", pu), ("'Pinia'", st), ("],", pu)],
        [("  ships", pr), (": ", pu), ("'high-quality, low-bug'", st), (",", pu)],
        [("})", pu)],
        [("</", pu), ("script", kw), (">", pu)],
    ]
    lh, size, cx = 22, 11.5, X + 44
    y0 = Y + 62
    for i in range(len(code)):
        s.t(X + 30, y0 + i * lh, str(i + 1), "JB4", 10, "tert", anchor="end")
    hl = s.uid("hl")
    kf = "".join(f"{i / len(code) * 100:.1f}%{{transform:translateY({i * lh}px)}}" for i in range(len(code)))
    s.css.append(f"@keyframes {hl}{{{kf}100%{{transform:translateY({(len(code) - 1) * lh}px)}}}}"
                 f".{hl}{{animation:{hl} 5.4s steps(1) 1s infinite}}")
    s.add(f'<rect class="{hl} loop" x="{X + 1}" y="{y0 - 15}" width="{EW - 2}" height="{lh}" fill="{c["accent"]}" fill-opacity=".06"/>')
    code_typer(s, cx, y0, lh, code, size, 16)
    s.add(f'<path d="M{X} {Y + EH - 28}h{EW}" stroke="{c["hair"]}"/>')
    s.add(f'<circle class="pulse" cx="{X + 18}" cy="{Y + EH - 14}" r="3" fill="{c["accent"]}"/>')
    s.t(X + 28, Y + EH - 10, "Elham.vue · saved · UTF-8", "JB4", 10, "subtle")
    s.add("</g>")
    return s


# ---------------------------------------------------------------- before MCI

EARLIER = [
    ("Alvan Digital Marketing", "Front-End Developer", "Apr 2021 – Mar 2022",
     ["Custom web services for clients", "SPAs for tailored ad campaigns"],
     ["Ofogh Kourosh", "Pegah", "Versatile"]),
    ("Startups & freelance", "Front-End Developer", "Sep 2017 – Dec 2020",
     ["ZSP: full-time for one year", "Medtouriran: Sharif accelerator, 10 months", "The Core and independent clients"],
     ["Zanbagh Sepid Pasargad", "Medtouriran", "The Core"]),
]


def earlier(theme: str) -> Svg:
    s = Svg("earlier", 330, theme, "Before MCI: Alvan Digital Marketing 2021–2022 (clients Ofogh Kourosh, Pegah, Versatile); startups and freelance 2017–2020 (ZSP, Medtouriran, The Core)")
    c = s.c
    s.frame()
    s.header("BEFORE MCI · 2017 – 2022", "Where the craft started")
    spot = s.uid("spot")
    s.css.append(f"@keyframes {spot}{{0%,100%{{opacity:0}}8%,40%{{opacity:1}}50%{{opacity:0}}}}"
                 f".{spot}{{opacity:0;animation:{spot} 8s ease-in-out infinite}}")
    cw, top, ch = 392, 104, 196
    for i, (org, role, dates, pts, chips) in enumerate(EARLIER):
        x = 40 + i * (cw + 16)
        dl = .3 + i * .2
        s.add(f'<g class="rise" style="{d(dl)}">')
        s.add(f'<rect x="{x}" y="{top}" width="{cw}" height="{ch}" rx="12" fill="{c["surface2"]}" stroke="{c["hair"]}"/>')
        s.add(f'<rect class="{spot} loop" style="animation-delay:{1.5 + i * 4}s" x="{x}" y="{top}" width="{cw}" height="{ch}" rx="12" '
              f'fill="{c["accent"]}" fill-opacity=".035" stroke="{c["accent"]}" stroke-opacity=".7"/>')
        s.t(x + 20, top + 34, org, "G6", 17, "ink", ls=-0.4)
        s.t(x + cw - 20, top + 34, dates, "JB4", 10.5, "subtle", anchor="end")
        s.t(x + 20, top + 54, role, "G5", 12.5, "accent", ls=-0.1)
        for k, ptxt in enumerate(pts):
            yy = top + 82 + k * 22
            s.add(f'<rect x="{x + 20}" y="{yy - 8}" width="6" height="6" rx="1.5" fill="{c["accent"]}" fill-opacity=".7" transform="rotate(45 {x + 23} {yy - 5})"/>')
            s.t(x + 36, yy, ptxt, "G4", 13, "muted", ls=-0.1)
        cx = x + 20
        for k, chip in enumerate(chips):
            tw = measure(chip, "JB4", 10.5) + 16
            s.add(f'<g class="rise" style="{d(dl + .5 + k * .08)}"><rect x="{cx:.1f}" y="{top + ch - 40}" width="{tw:.1f}" height="22" rx="11" '
                  f'fill="{c["surface"]}" stroke="{c["hair2"]}"/>{s.text(cx + 8, top + ch - 25, chip, "JB4", 10.5, "muted")}</g>')
            cx += tw + 6
        s.add("</g>")
    return s


# ---------------------------------------------------------------- strengths bento

def icon(s: Svg, kind: str, x: float, y: float) -> str:
    """24px line icons, each with its own idle motion."""
    c = s.c
    a = c["accent"]
    sw = 'fill="none" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"'
    if kind == "bolt":
        f = s.uid("fl")
        s.css.append(f"@keyframes {f}{{0%,70%,100%{{opacity:1}}74%{{opacity:.2}}78%{{opacity:1}}82%{{opacity:.35}}}}.{f}{{animation:{f} 3s infinite}}")
        return f'<path class="{f} loop" d="M{x + 13} {y + 2}l-8 12h6l-2 9 9-13h-6z" stroke="{a}" {sw}/>'
    if kind == "link":
        p = f"M{x + 6} {y + 12}H{x + 18}"
        return (f'<circle cx="{x + 5}" cy="{y + 12}" r="4" stroke="{a}" {sw}/><circle cx="{x + 19}" cy="{y + 12}" r="4" stroke="{a}" {sw}/>'
                f'<path d="{p}" stroke="{c["hair2"]}" {sw}/><circle r="1.8" fill="{a}"><animateMotion dur="1.6s" repeatCount="indefinite" '
                f'path="M{x + 9} {y + 12}H{x + 15}M{x + 15} {y + 12}" keyPoints="0;1;0" keyTimes="0;.5;1" calcMode="linear"/></circle>')
    if kind == "gauge":
        n = s.uid("needle")
        s.css.append(f"@keyframes {n}{{0%,100%{{transform:rotate(-60deg)}}50%{{transform:rotate(50deg)}}}}"
                     f".{n}{{transform-origin:{x + 12}px {y + 17}px;animation:{n} 2.4s cubic-bezier(.5,0,.3,1) infinite}}")
        return (f'<path d="M{x + 2} {y + 17}a10 10 0 0 1 20 0" stroke="{a}" {sw}/>'
                f'<path class="{n} loop" d="M{x + 12} {y + 17}V{y + 9}" stroke="{c["ink"]}" {sw}/><circle cx="{x + 12}" cy="{y + 17}" r="1.8" fill="{a}"/>')
    if kind == "branch":
        out = [f'<path d="M{x + 6} {y + 4}V{y + 20}M{x + 6} {y + 11}c6 0 12-2 12-7" stroke="{c["hair2"]}" {sw}/>']
        for k, (px, py) in enumerate([(x + 6, y + 4), (x + 18, y + 4), (x + 6, y + 20)]):
            out.append(f'<circle class="pulse" style="animation-delay:{k * .5}s" cx="{px}" cy="{py}" r="2.8" fill="{a}"/>')
        return "".join(out)
    if kind == "shield":
        ck = s.uid("ck")
        s.css.append(f"@keyframes {ck}{{0%,15%{{stroke-dashoffset:12}}45%,85%{{stroke-dashoffset:0}}100%{{stroke-dashoffset:12}}}}"
                     f".{ck}{{stroke-dasharray:12;animation:{ck} 3s ease-in-out infinite}}")
        return (f'<path d="M{x + 12} {y + 2}l8 3v6c0 6-4 10-8 11-4-1-8-5-8-11V{y + 5}z" stroke="{a}" {sw}/>'
                f'<path class="{ck} loop" d="M{x + 8.5} {y + 12}l2.5 2.5 4.5-5" stroke="{c["ink"]}" {sw}/>')
    if kind == "loop":
        return (f'<g class="spin" style="animation-duration:4s"><path d="M{x + 20} {y + 12}a8 8 0 1 1-2.3-5.7" stroke="{a}" {sw}/>'
                f'<path d="M{x + 18} {y + 2}v5h-5" stroke="{a}" {sw}/></g>')
    if kind == "search":
        m = s.uid("mag")
        s.css.append(f"@keyframes {m}{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(5px,-2px)}}}}.{m}{{animation:{m} 2.6s ease-in-out infinite}}")
        return (f'<g class="{m} loop"><circle cx="{x + 9}" cy="{y + 10}" r="6" stroke="{a}" {sw}/>'
                f'<path d="M{x + 13.5} {y + 14.5}l5 5" stroke="{a}" {sw}/></g>')
    return ""


STRENGTHS = [
    ("search", "Problem solving & debugging", "monitored production and resolved reported issues at MCI"),
    ("bolt", "Fast, self-directed learner", "largely self-taught"),
    ("link", "Design & back end", "design · Java · Laravel"),
    ("gauge", "Decisions under pressure", "production support"),
    ("branch", "Mentoring & sharing", "knowledge sharing"),
    ("shield", "Ownership & accountability", "first commit → upkeep"),
    ("loop", "Scrum / agile teamwork", "teamwork in sprints"),
]


def strengths(theme: str) -> Svg:
    s = Svg("strengths", 356, theme, "Strengths: problem solving and debugging, fast self-directed learner, collaboration with design and back end, decision-making under pressure, mentoring, ownership, Scrum/agile teamwork")
    c = s.c
    s.frame()
    s.header("HOW I WORK", "Strengths teammates count on")
    gap, top, th = 12, 104, 104
    colw = (W - 80 - 3 * gap) / 4
    slots = [(0, 0, 2), (2, 0, 1), (3, 0, 1), (0, 1, 1), (1, 1, 1), (2, 1, 1), (3, 1, 1)]
    spot = s.uid("spot")
    n = len(STRENGTHS)
    s.css.append(f"@keyframes {spot}{{0%,100%{{opacity:0}}3%,11%{{opacity:1}}15%{{opacity:0}}}}"
                 f".{spot}{{opacity:0;animation:{spot} {n * 1.3:.1f}s ease-in-out infinite}}")
    for i, ((kind, title, sub), (col, row, span)) in enumerate(zip(STRENGTHS, slots)):
        x = 40 + col * (colw + gap)
        y = top + row * (th + gap)
        w = colw * span + gap * (span - 1)
        dl = .3 + i * .08
        s.add(f'<g class="rise" style="{d(dl)}">')
        s.add(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{th}" rx="12" fill="{c["surface2"]}" stroke="{c["hair"]}"/>')
        s.add(f'<rect class="{spot} loop" style="animation-delay:{2 + i * 1.3:.1f}s" x="{x:.1f}" y="{y}" width="{w:.1f}" height="{th}" rx="12" '
              f'fill="{c["accent"]}" fill-opacity=".04" stroke="{c["accent"]}" stroke-opacity=".7"/>')
        s.add(f'<rect x="{x + 16:.1f}" y="{y + 16}" width="36" height="36" rx="9" fill="{c["accent"]}" fill-opacity=".1" stroke="{c["accent"]}" stroke-opacity=".3"/>')
        s.add(icon(s, kind, x + 22, y + 22))
        s.t(x + 16, y + 76, title, "G5", 13.5 if span == 1 else 15, "ink", ls=-0.15)
        s.t(x + 16, y + 94, sub, "JB4", 10, "subtle")
        if span == 2:  # a log where an error line turns green, again and again
            lx, ly = x + w - 200, y + 14
            s.add(f'<rect x="{lx:.1f}" y="{ly}" width="184" height="46" rx="8" fill="{c["surface"]}" stroke="{c["hair"]}"/>')
            fx = s.uid("fix")
            s.css.append(f"@keyframes {fx}a{{0%,40%{{opacity:1}}50%,90%{{opacity:0}}100%{{opacity:1}}}}"
                         f"@keyframes {fx}b{{0%,40%{{opacity:0}}50%,90%{{opacity:1}}100%{{opacity:0}}}}"
                         f".{fx}a{{animation:{fx}a 5s ease infinite}}.{fx}b{{opacity:0;animation:{fx}b 5s ease infinite}}")
            s.add(s.text(lx + 10, ly + 18, "GET /alarms  200  42ms", "JB4", 9.5, "subtle", style="white-space:pre", attrs=' xml:space="preserve"'))
            s.add(f'<g class="{fx}a loop">{s.text(lx + 10, ly + 35, "✕ TypeError: row is undefined", "JB4", 9.5, "red")}</g>')
            s.add(f'<g class="{fx}b loop">{s.text(lx + 10, ly + 35, "✓ fixed · tests passing", "JB4", 9.5, "accent")}</g>')
        s.add("</g>")
    return s


# ---------------------------------------------------------------- education & languages

def education(theme: str) -> Svg:
    s = Svg("education", 236, theme, "Education: B.Sc. Electrical Engineering, Electronics, Elm-o-Farhang University, Tehran, 2014–2020. Languages: Persian native, English upper-intermediate")
    c = s.c
    s.frame()
    s.aurora([(140, 230, 90, "teal", 40), (760, 20, 80, "accent", -40)])
    half = (W - 80 - 16) / 2
    # education tile with a little circuit
    x, y, h = 40, 28, 180
    s.add(f'<g class="rise"><rect x="{x}" y="{y}" width="{half}" height="{h}" rx="12" fill="{c["surface2"]}" stroke="{c["hair"]}"/>')
    s.t(x + 20, y + 30, "EDUCATION", "JB5", 11, "accent", ls=1.5)
    s.t(x + 20, y + 62, "B.Sc. Electrical Engineering", "G6", 17, "ink", ls=-0.4)
    s.t(x + 20, y + 84, "Electronics", "G5", 13.5, "muted", ls=-0.1)
    s.t(x + 20, y + 120, "Elm-o-Farhang University · Tehran", "G4", 13, "muted")
    s.t(x + 20, y + 142, "2014 – 2020", "JB4", 10.5, "subtle")
    trace = f"M{x + 250} {y + 150} H{x + 300} V{y + 110} H{x + 340} V{y + 60} H{x + 370}"
    s.add(f'<path d="{trace}" fill="none" stroke="{c["hair2"]}" stroke-width="1.6"/>')
    s.add(f'<path class="draw" style="{d(.6)};stroke-dasharray:240;stroke-dashoffset:240" d="{trace}" fill="none" stroke="{c["accent"]}" stroke-width="1.6" stroke-opacity=".6"/>')
    for px, py in [(x + 250, y + 150), (x + 300, y + 110), (x + 340, y + 60), (x + 370, y + 60)]:
        s.add(f'<circle cx="{px}" cy="{py}" r="3.5" fill="{c["surface"]}" stroke="{c["accent"]}" stroke-width="1.4"/>')
    s.add(f'<rect x="{x + 300}" y="{y + 118}" width="44" height="22" rx="4" fill="{c["surface"]}" stroke="{c["hair2"]}"/>'
          + "".join(f'<path d="M{x + 307 + k * 9} {y + 118}v-5M{x + 307 + k * 9} {y + 140}v5" stroke="{c["hair2"]}" stroke-width="1.4"/>' for k in range(4)))
    s.add(f'<circle r="3" fill="{c["accent2"]}"><animateMotion dur="2.4s" repeatCount="indefinite" path="{trace}"/></circle></g>')
    # languages tile with growing bars
    x2 = x + half + 16
    s.add(f'<g class="rise" style="{d(.2)}"><rect x="{x2}" y="{y}" width="{half}" height="{h}" rx="12" fill="{c["surface2"]}" stroke="{c["hair"]}"/>')
    s.t(x2 + 20, y + 30, "LANGUAGES", "JB5", 11, "accent", ls=1.5)
    bw = half - 40
    for k, (lang, lvl, frac) in enumerate([("Persian", "native", 1.0), ("English", "upper-intermediate", .7)]):
        yy = y + 66 + k * 56
        s.t(x2 + 20, yy, lang, "G6", 15, "ink", ls=-0.3)
        s.t(x2 + 20 + bw, yy, lvl, "JB4", 10.5, "subtle", anchor="end")
        s.add(f'<rect x="{x2 + 20}" y="{yy + 12}" width="{bw:.1f}" height="8" rx="4" fill="{c["surface3"]}"/>')
        s.add(f'<rect class="grow" style="{d(.6 + k * .3)}" x="{x2 + 20}" y="{yy + 12}" width="{bw * frac:.1f}" height="8" rx="4" fill="{c["accent"]}"/>')
    s.add("</g>")
    return s


# ---------------------------------------------------------------- coder scene

def coder(theme: str) -> Svg:
    s = Svg("coder", 330, theme, "Illustration: a girl with black curly hair and round glasses coding on a laptop, with a code window, coffee and a plant")
    c = s.c
    dark = theme == "dark"
    skin, skin2 = "#f7dccb", "#e9bea3"
    hair, hair_line = "#141416", ("#34363d" if dark else "#3a3c42")
    sweater, sweater2 = ("#1f8a63", "#176c4d") if dark else ("#2aa476", "#1f8a63")
    lap, lap2 = ("#2b2e35", "#3a3e46") if dark else ("#d5d9df", "#e6e9ed")
    s.frame()
    s.aurora([(440, 150, 120, "accent", 30), (160, 260, 90, "teal", 40), (760, 90, 90, "blue", -40)])
    pid, mid = s.uid("dots"), s.uid("mask")
    s.defs.append(f'<pattern id="{pid}" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{c["dot"]}"/></pattern>')
    s.defs.append(f'<radialGradient id="{mid}g" cx=".5" cy=".45" r=".6"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>'
                  f'<mask id="{mid}"><rect width="{W}" height="{s.h}" fill="url(#{mid}g)"/></mask>')
    s.add(f'<rect x="1" y="1" width="{W - 2}" height="{s.h - 2}" rx="15" fill="url(#{pid})" mask="url(#{mid})"/>')
    s.glow_border(10)

    # terminal caption + status pill
    s.t(32, 38, "~/elham $ npm run dev", "JB4", 12, "subtle", cls="rise")
    cw_ = measure("~/elham $ npm run dev", "JB4", 12)
    s.add(f'<rect class="blink" x="{34 + cw_:.1f}" y="27" width="7" height="14" rx="1" fill="{c["accent"]}"/>')
    st = s.uid("st")
    s.css.append(f"@keyframes {st}a{{0%,45%{{opacity:1}}50%,95%{{opacity:0}}100%{{opacity:1}}}}"
                 f"@keyframes {st}b{{0%,45%{{opacity:0}}50%,95%{{opacity:1}}100%{{opacity:0}}}}"
                 f".{st}a{{animation:{st}a 7s ease infinite}}.{st}b{{opacity:0;animation:{st}b 7s ease infinite}}")
    for k, (lab, tone) in enumerate([("compiling…", "subtle"), ("ready · 0 errors", "accent")]):
        lw = measure(lab, "JB5", 10.5) + 30
        s.add(f'<g class="{st}{"ab"[k]} loop"><rect x="{W - 32 - lw:.1f}" y="22" width="{lw:.1f}" height="22" rx="11" '
              f'fill="{c["accent"] if k else c["hair2"]}" fill-opacity="{.14 if k else .5}"/>'
              f'<circle class="pulse" cx="{W - 32 - lw + 12:.1f}" cy="33" r="3" fill="{c[tone]}"/>'
              f'{s.text(W - 32 - lw + 21, 37, lab, "JB5", 10.5, tone)}</g>')

    # desk
    s.add(f'<rect x="110" y="276" width="660" height="10" rx="5" fill="{c["hair2"]}"/>')
    s.add(f'<ellipse cx="440" cy="292" rx="300" ry="6" fill="#000" fill-opacity="{.25 if dark else .06}"/>')

    # plant (left), swaying
    sw = s.uid("sway")
    s.css.append(f"@keyframes {sw}{{0%,100%{{transform:rotate(-4deg)}}50%{{transform:rotate(4deg)}}}}"
                 f".{sw}{{transform-box:fill-box;transform-origin:50% 100%;animation:{sw} 4.5s ease-in-out infinite}}")
    s.add(f'<g class="{sw} loop">')
    for ang, ln, dl in [(-38, 40, 0), (-12, 52, .4), (16, 46, .8), (40, 36, 1.2)]:
        rad = math.radians(ang - 90)
        ex, ey = 186 + ln * math.cos(rad), 246 + ln * math.sin(rad)
        s.add(f'<path d="M186 246 Q{186 + ln * .2 * math.cos(rad) - 6:.1f} {246 + ln * .6 * math.sin(rad):.1f} {ex:.1f} {ey:.1f}" stroke="{sweater2}" stroke-width="2" fill="none"/>'
              f'<ellipse cx="{ex:.1f}" cy="{ey:.1f}" rx="7" ry="13" transform="rotate({ang} {ex:.1f} {ey:.1f})" fill="{sweater}"/>')
    s.add("</g>")
    s.add(f'<path d="M168 246h36l-5 30h-26z" fill="{c["orange"]}" fill-opacity=".85"/><rect x="165" y="242" width="42" height="8" rx="3" fill="{c["orange"]}"/>')

    # mug with steam
    s.add(f'<rect x="246" y="240" width="30" height="36" rx="6" fill="{lap2 if dark else "#ffffff"}" stroke="{c["hair2"]}"/>'
          f'<path d="M276 248c10 0 10 18 0 18" fill="none" stroke="{c["hair2"]}" stroke-width="3"/>'
          f'<rect x="246" y="254" width="30" height="6" fill="{c["accent"]}" fill-opacity=".7"/>')
    steam = s.uid("steam")
    s.css.append(f"@keyframes {steam}{{0%{{transform:translateY(6px);opacity:0}}30%{{opacity:.8}}100%{{transform:translateY(-16px);opacity:0}}}}"
                 f".{steam}{{animation:{steam} 3s ease-out infinite;opacity:0}}")
    for k, sx in enumerate([254, 266]):
        s.add(f'<path class="{steam} loop" style="animation-delay:{k * 1.4}s" d="M{sx} 234c-5-6 5-10 0-16s5-10 0-14" fill="none" '
              f'stroke="{c["subtle"]}" stroke-width="2" stroke-linecap="round"/>')

    # code window (right)
    X, Y, WW, WH = 600, 62, 220, 212
    s.add(f'<g class="rise" style="{d(.3)}"><rect x="{X}" y="{Y}" width="{WW}" height="{WH}" rx="12" fill="{c["surface2"]}" fill-opacity=".95" stroke="{c["hair2"]}"/>'
          f'<path d="M{X} {Y + 28}h{WW}" stroke="{c["hair"]}"/>'
          + "".join(f'<circle cx="{X + 14 + k * 11}" cy="{Y + 14}" r="3.5" fill="{c["hair2"]}"/>' for k in range(3))
          + s.text(X + 52, Y + 18, "Dashboard.vue", "JB4", 10.5, "subtle"))
    bars = [(0, 60, "blue"), (1, 92, "muted"), (2, 70, "accent"), (2, 104, "orange"), (1, 48, "muted"), (0, 40, "blue"),
            (0, 76, "subtle"), (1, 120, "accent")]
    nb = len(bars)
    T = 8.0
    for i, (ind, bw_, colr) in enumerate(bars):
        by = Y + 44 + i * 16
        bx = X + 28 + ind * 14
        a0 = (0.4 + i * .45) / T * 100
        cls = s.uid("bar")
        s.css.append(f"@keyframes {cls}{{0%,{a0:.1f}%{{transform:scaleX(0)}}{a0 + 4:.1f}%,88%{{transform:scaleX(1)}}94%,100%{{transform:scaleX(0)}}}}"
                     f".{cls}{{transform-box:fill-box;transform-origin:0 50%;transform:scaleX(0);animation:{cls} {T}s cubic-bezier(.3,.7,.2,1) infinite}}"
                     f"@media (prefers-reduced-motion:reduce){{.{cls}{{transform:none!important}}}}")
        s.add(s.text(X + 16, by + 6, str(i + 1), "JB4", 8.5, "tert", anchor="end"))
        s.add(f'<rect class="{cls} loop" x="{bx}" y="{by}" width="{bw_}" height="7" rx="3.5" fill="{c[colr]}" fill-opacity=".85"/>')
    ok = s.uid("ok")
    s.css.append(f"@keyframes {ok}{{0%,52%{{opacity:0;transform:translateY(6px)}}58%,86%{{opacity:1;transform:none}}92%,100%{{opacity:0}}}}"
                 f".{ok}{{opacity:0;animation:{ok} {T}s ease infinite}}")
    tl = measure("✓ build passed", "JB5", 10)
    s.add(f'<g class="{ok} loop"><rect x="{X + WW - tl - 34:.1f}" y="{Y + WH - 30}" width="{tl + 20:.1f}" height="20" rx="10" fill="{c["accent"]}" fill-opacity=".16" '
          f'stroke="{c["accent"]}" stroke-opacity=".5"/>{s.text(X + WW - tl - 24, Y + WH - 16, "✓ build passed", "JB5", 10, "accent")}</g></g>')

    # floating code glyphs
    fl = s.uid("float")
    s.css.append(f"@keyframes {fl}{{0%{{transform:translateY(10px);opacity:0}}20%{{opacity:.9}}80%{{opacity:.9}}100%{{transform:translateY(-26px);opacity:0}}}}"
                 f".{fl}{{animation:{fl} 5s ease-in-out infinite;opacity:0}}")
    for k, (gx, gy, g) in enumerate([(318, 116, "</>"), (540, 98, "{ }"), (350, 60, "=>"), (562, 252, "v-for"), (300, 196, "( )")]):
        s.add(f'<g class="{fl} loop" style="animation-delay:{k * 1.0:.1f}s">{s.text(gx, gy, g, "JB5", 13, "accent", anchor="middle")}</g>')

    # --- the girl
    cx, hy = 440, 140
    s.add(f'<circle cx="{cx}" cy="{hy - 2}" r="80" fill="{c["accent"]}" fill-opacity="{.10 if dark else .07}"/>')
    # neck + torso + arms (the laptop is drawn over the arms)
    s.add(f'<rect x="{cx - 9}" y="{hy + 34}" width="18" height="30" rx="7" fill="{skin2}"/>')
    s.add(f'<path d="M{cx - 70} 280 C{cx - 70} 238 {cx - 50} 210 {cx - 22} 204 L{cx + 22} 204 C{cx + 50} 210 {cx + 70} 238 {cx + 70} 280 Z" fill="{sweater}"/>')
    s.add(f'<path d="M{cx - 20} 204 Q{cx} 220 {cx + 20} 204" fill="none" stroke="{sweater2}" stroke-width="5" stroke-linecap="round"/>')
    for side in (-1, 1):
        s.add(f'<path d="M{cx + side * 46} 214 Q{cx + side * 78} 238 {cx + side * 72} 270" fill="none" stroke="{sweater}" stroke-width="18" stroke-linecap="round"/>')
    bob = s.uid("bob")
    s.css.append(f"@keyframes {bob}{{0%,100%{{transform:translateY(0) rotate(0)}}25%{{transform:translateY(1.5px) rotate(-1.2deg)}}"
                 f"50%{{transform:translateY(0) rotate(0)}}75%{{transform:translateY(1.5px) rotate(1.2deg)}}}}"
                 f".{bob}{{transform-origin:{cx}px {hy + 40}px;animation:{bob} 2.4s ease-in-out infinite}}")
    s.add(f'<g class="{bob} loop">')
    # hair: one solid crown (no gaps) with a softly wavy edge
    pts = []
    for k in range(0, 41):
        t = math.pi + k / 40 * math.pi
        rr = 1 + .045 * math.sin(k * 1.9)
        pts.append((cx + 52 * rr * math.cos(t), hy - 4 + 58 * rr * math.sin(t)))
    crown = "M" + " L".join(f"{x_:.1f} {y_:.1f}" for x_, y_ in pts) + f" L{cx + 50} {hy + 12} L{cx - 50} {hy + 12} Z"
    s.add(f'<path d="{crown}" fill="{hair}" stroke="{hair}" stroke-width="6" stroke-linejoin="round"/>')
    # curly locks that start at the ears and fall beside the face
    for side in (-1, 1):
        lk = s.uid("lock")
        ox_, oy_ = cx + side * 40, hy - 2
        s.css.append(f"@keyframes {lk}{{0%,100%{{transform:rotate(0)}}50%{{transform:rotate({side * 2.5}deg)}}}}"
                     f".{lk}{{transform-origin:{ox_}px {oy_}px;animation:{lk} 3.2s ease-in-out infinite}}")
        edge = []
        for j in range(9):
            yy = hy - 8 + j * 6.5
            edge.append((cx + side * (55 + 4 * math.sin(j * 1.7)), yy))
        body = (f"M{cx + side * 30} {hy - 14} " + " ".join(f"L{x_:.1f} {y_:.1f}" for x_, y_ in edge)
                + f" Q{cx + side * 54} {hy + 54} {cx + side * 40} {hy + 52} Q{cx + side * 30} {hy + 46} {cx + side * 31} {hy + 20} Z")
        g = [f'<g class="{lk} loop"><path d="{body}" fill="{hair}" stroke="{hair}" stroke-width="5" stroke-linejoin="round"/>']
        rings = [(cx + side * 57, hy + 2, 10), (cx + side * 59, hy + 20, 10.5), (cx + side * 55, hy + 38, 10),
                 (cx + side * 45, hy + 50, 9.5), (cx + side * 34, hy + 48, 8)]
        for i, (px, py, r) in enumerate(rings):
            bc = s.uid("ring")
            s.css.append(f"@keyframes {bc}{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(1.8px)}}}}"
                         f".{bc}{{animation:{bc} {1.8 + i * .3:.1f}s ease-in-out {i * .2:.1f}s infinite}}")
            g.append(f'<g class="{bc} loop"><circle cx="{px:.1f}" cy="{py:.1f}" r="{r}" fill="{hair}"/>'
                     f'<path d="M{px - side * r * .45:.1f} {py - r * .2:.1f} a{r * .42:.1f} {r * .42:.1f} 0 1 {1 if side > 0 else 0} {side * r * .6:.1f} {r * .35:.1f}" '
                     f'fill="none" stroke="{"#3b3e47" if dark else "#45484f"}" stroke-width="1.3" stroke-linecap="round" stroke-opacity=".9"/></g>')
        g.append("</g>")
        s.add("".join(g))
    # crown curl texture
    for px, py in [(cx - 30, hy - 44), (cx + 2, hy - 54), (cx + 32, hy - 42), (cx - 46, hy - 18), (cx + 46, hy - 18)]:
        s.add(f'<path d="M{px - 5} {py} a5 5 0 1 1 6 4 a3 3 0 1 1 -3 -3" fill="none" stroke="{"#3b3e47" if dark else "#45484f"}" stroke-width="1.3" stroke-linecap="round" stroke-opacity=".9"/>')
    # face
    s.add(f'<ellipse cx="{cx}" cy="{hy + 4}" rx="34" ry="39" fill="{skin}"/>')
    s.add(f'<ellipse cx="{cx}" cy="{hy + 28}" rx="24" ry="12" fill="{skin2}" fill-opacity=".22"/>')
    for side in (-1, 1):
        s.add(f'<ellipse cx="{cx + side * 33}" cy="{hy + 8}" rx="5.5" ry="8.5" fill="{skin}"/>'
              f'<path d="M{cx + side * 33} {hy + 4} q{side * 2.5} 3 0 7" fill="none" stroke="{skin2}" stroke-width="1.4" stroke-linecap="round"/>'
              f'<circle class="pulse" cx="{cx + side * 33}" cy="{hy + 17}" r="2" fill="{c["accent"]}"/>')
    # full hair cap over the top of the face, with a soft side-part hairline (no skin shows above it)
    s.add(f'<path d="M{cx - 40} {hy + 4} C{cx - 42} {hy - 54} {cx + 42} {hy - 54} {cx + 40} {hy + 4} '
          f'C{cx + 34} {hy - 10} {cx + 20} {hy - 20} {cx + 4} {hy - 17} C{cx - 10} {hy - 24} {cx - 28} {hy - 16} {cx - 40} {hy + 4} Z" fill="{hair}"/>')
    # curly bangs: a row of little ringlets along the hairline
    shine = "#3b3e47" if dark else "#45484f"
    for i, (px, py, r) in enumerate([(cx - 33, hy - 6, 7.5), (cx - 23, hy - 14, 8), (cx - 11, hy - 18, 8), (cx + 2, hy - 16, 7.5),
                                      (cx + 14, hy - 18, 8), (cx + 26, hy - 13, 8), (cx + 34, hy - 4, 7.5)]):
        bg_ = s.uid("bang")
        s.css.append(f"@keyframes {bg_}{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(1.2px)}}}}"
                     f".{bg_}{{animation:{bg_} {1.6 + (i % 3) * .3:.1f}s ease-in-out {i * .15:.2f}s infinite}}")
        s.add(f'<g class="{bg_} loop"><circle cx="{px}" cy="{py}" r="{r}" fill="{hair}"/>'
              f'<path d="M{px - r * .45:.1f} {py:.1f} a{r * .42:.1f} {r * .42:.1f} 0 1 1 {r * .55:.1f} {r * .38:.1f}" fill="none" stroke="{shine}" stroke-width="1.5" stroke-linecap="round"/></g>')
    # glossy shine on the crown
    s.add(f'<path d="M{cx - 26} {hy - 40} q14 -12 30 -8" fill="none" stroke="{shine}" stroke-width="2.5" stroke-linecap="round" stroke-opacity=".8"/>')
    # brows, eyes (blinking, with lashes), blush, nose, smile
    s.add(f'<path d="M{cx - 21} {hy - 6} q8 -4 14 -1 M{cx + 7} {hy - 7} q6 -3 14 1" fill="none" stroke="{hair}" stroke-width="2.3" stroke-linecap="round"/>')
    bl = s.uid("blink")
    s.css.append(f"@keyframes {bl}{{0%,90%,100%{{transform:scaleY(1)}}94%{{transform:scaleY(.1)}}}}"
                 f".{bl}{{transform-box:fill-box;transform-origin:50% 50%;animation:{bl} 4.2s ease-in-out infinite}}")
    for side, ex in ((-1, cx - 13), (1, cx + 13)):
        s.add(f'<g class="{bl} loop"><ellipse cx="{ex}" cy="{hy + 5}" rx="3.6" ry="4.6" fill="#2a1d14"/>'
              f'<circle cx="{ex + 1.3}" cy="{hy + 3.3}" r="1.2" fill="#fff"/>'
              f'<path d="M{ex + side * 3} {hy + 1} l{side * 3} -2.5" stroke="#2a1d14" stroke-width="1.3" stroke-linecap="round" stroke-opacity=".9"/></g>')
    s.add(f'<circle cx="{cx - 21}" cy="{hy + 18}" r="5.5" fill="#f29b9b" fill-opacity=".4"/><circle cx="{cx + 21}" cy="{hy + 18}" r="5.5" fill="#f29b9b" fill-opacity=".4"/>')
    s.add(f'<path d="M{cx} {hy + 9} q-2 6 1 8" fill="none" stroke="{skin2}" stroke-width="1.8" stroke-linecap="round"/>')
    s.add(f'<path d="M{cx - 8} {hy + 24} q8 7 16 0" fill="none" stroke="#c0605a" stroke-width="2.2" stroke-linecap="round"/>')
    s.add("</g>")
    s.add(f'<ellipse class="pulse" style="animation-duration:3.6s" cx="{cx}" cy="{hy + 70}" rx="70" ry="26" fill="{c["accent"]}" fill-opacity=".08"/>')

    # laptop (back of the lid faces us)
    s.add(f'<rect x="{cx - 80}" y="206" width="160" height="66" rx="8" fill="{lap}" stroke="{lap2}" stroke-width="1.5"/>')
    s.add(f'<rect x="{cx - 92}" y="270" width="184" height="7" rx="3.5" fill="{lap2}"/>')
    lg = s.uid("logo")
    s.css.append(f"@keyframes {lg}{{0%,100%{{opacity:.55}}50%{{opacity:1}}}}.{lg}{{animation:{lg} 2.6s ease-in-out infinite}}")
    s.add(f'<g class="{lg} loop"><circle cx="{cx}" cy="239" r="16" fill="{c["accent"]}" fill-opacity=".14"/>'
          + s.text(cx, 244, "</>", "JB5", 14, "accent", anchor="middle") + "</g>")
    # typing hands on the keyboard edge
    for side in (-1, 1):
        ty = s.uid("type")
        s.css.append(f"@keyframes {ty}{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-3px)}}}}"
                     f".{ty}{{animation:{ty} .32s ease-in-out {0 if side < 0 else .16}s infinite}}")
        s.add(f'<g class="{ty} loop"><ellipse cx="{cx + side * 66}" cy="273" rx="11" ry="6.5" fill="{skin}"/>'
              f'<path d="M{cx + side * 66 - 6} 271 v4 M{cx + side * 66} 270 v5 M{cx + side * 66 + 6} 271 v4" stroke="{skin2}" stroke-width="1.2" stroke-linecap="round"/></g>')
    return s


# ---------------------------------------------------------------- main

CARDS = [coder, hero, about, mci, projects, earlier, toolbox, timeline, strengths, references, education, contact]

if __name__ == "__main__":
    for theme in THEMES:
        out = ROOT / "assets" / theme
        out.mkdir(parents=True, exist_ok=True)
        for fn in CARDS:
            svg = fn(theme)
            data = svg.render()
            (out / f"{svg.name}.svg").write_text(data, encoding="utf-8")
            print(f"{theme}/{svg.name}.svg  {len(data) / 1024:.0f} KB")
