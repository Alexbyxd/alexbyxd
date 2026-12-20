#!/usr/bin/env python3
"""
workspace.py - deterministic stdlib-only generator for the tmux tiling workspace
assets that back the GitHub profile README (dark only, self-contained SVGs).

Usage:
    python3 scripts/workspace.py              # writes every asset into assets/
    python3 scripts/workspace.py -o out/dir   # writes into another directory

Writes ten SVG assets:

    ws-status.svg         960x30   violet tmux status bar
    ws-hero.svg           960x392  vim profile.yml + ASCII particle logo morph
    ws-fastfetch.svg      960x280  cmatrix rain + fastfetch + activity heatmap
    ws-stack.svg          960x452  stack-inspector install stream (reuses download_bar.py)
    ws-signals.svg        960x592  skill/language radars + flow metrics + language mix
    ws-socials.svg        960x270  ssh connect --socials with the four channel cards
    ws-tile-linkedin.svg  430x62   clickable-looking social tile
    ws-tile-instagram.svg 430x62
    ws-tile-facebook.svg  430x62
    ws-tile-github.svg    430x62

Motion rules: the base markup always renders the readable end state. CSS
animations and @keyframes live exclusively inside
`@media (prefers-reduced-motion: no-preference)`. SMIL is used only where CSS
cannot do the job (the particle morph in ws-hero.svg and the cmatrix rain in
ws-fastfetch.svg), mirroring assets/whoami.svg.

Every value is deterministic: pseudo randomness comes from a fixed 32-bit LCG
(the same one the artboard uses for the contribution heatmap), never time().
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
ASSETS = ROOT / "assets"
sys.path.insert(0, str(SCRIPTS))

import download_bar  # noqa: E402

# --------------------------------------------------------------------------- #
# palette (design/github-profile-redesign/01-tiling-workspace.html)
# --------------------------------------------------------------------------- #
PANEL = "#000000"
BG = "#05070b"
LINE = "#262b36"
PANEL_INNER = "#1a1f28"
SEP = "#141920"
TEXT = "#e6edf3"
MUTED = "#8b949e"
DIM = "#6e7681"
ACCENT = "#a371f7"
ACCENT2 = "#bc8cff"
HOT = "#ffa657"
OK = "#3fb950"
RED = "#ff5f57"
AMBER = "#febc2e"
GREEN = "#28c840"
CHIP_BG = "#1a1430"
CHIP_BORDER = "#35295c"
CHIP_TXT = "#cbb8ff"
CHIP_WIN = "#a795da"

MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, "Fira Code", monospace'


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def adv(size: float) -> float:
    """Advance width of one monospace glyph."""
    return size * 0.6


def T(
    x: float,
    y: float,
    s: str,
    *,
    fill: str = TEXT,
    size: float = 11.0,
    weight: int | None = None,
    anchor: str | None = None,
    spacing: str | None = None,
    cls: str | None = "mono",
    raw: bool = False,
    extra: str | None = None,
) -> str:
    """One <text> element with explicit x/y and styling."""
    attrs: list[str] = []
    if cls:
        attrs.append(f'class="{cls}"')
    attrs.append(f'x="{x:.1f}"')
    attrs.append(f'y="{y:.1f}"')
    attrs.append(f'fill="{fill}"')
    attrs.append(f'font-size="{size:g}"')
    if weight is not None:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    if spacing:
        attrs.append(f'letter-spacing="{spacing}"')
    if extra:
        attrs.append(extra)
    body = s if raw else esc(s)
    return f'<text {" ".join(attrs)}>{body}</text>'


def span(
    s: str,
    *,
    cls: str | None = None,
    fill: str | None = None,
    size: float | None = None,
    weight: int | None = None,
) -> str:
    """A <tspan> run for multi-colour copy."""
    attrs: list[str] = []
    if cls:
        attrs.append(f'class="{cls}"')
    if fill:
        attrs.append(f'fill="{fill}"')
    if size is not None:
        attrs.append(f'font-size="{size:g}"')
    if weight is not None:
        attrs.append(f'font-weight="{weight}"')
    if not attrs:
        return esc(s)
    return f'<tspan {" ".join(attrs)}>{esc(s)}</tspan>'


def svg_doc(width: int, height: int, title: str, desc: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-labelledby="title desc">\n'
        f"  <title id=\"title\">{esc(title)}</title>\n"
        f"  <desc id=\"desc\">{esc(desc)}</desc>\n"
        f"{body}\n"
        f"</svg>\n"
    )


def media_style(key: str, width: int, *, base: str = "", motion: str = "",
                bar_h: int = 34, shine_dur: float = 7.5) -> str:
    """<style> block: static rules outside, every animation inside the media query."""
    base_lines = [f".mono{{font-family:{MONO}}}", ".up{text-transform:uppercase}",
                  ".shine{opacity:0}"]
    if base:
        base_lines.append(base)
    motion_lines: list[str] = []
    if width:
        motion_lines.append(
            f".shine{{opacity:1;animation:{key}-shine {shine_dur}s linear infinite}}"
        )
        motion_lines.append(
            f"@keyframes {key}-shine{{0%{{transform:translateX(-180px)}}"
            f"18%{{transform:translateX({width + 180}px)}}"
            f"100%{{transform:translateX({width + 180}px)}}}}"
        )
    if motion:
        motion_lines.append(motion)
    style = "  <style>\n    " + "\n    ".join(base_lines)
    if motion_lines:
        style += (
            "\n    @media (prefers-reduced-motion: no-preference){\n      "
            + "\n      ".join(motion_lines)
            + "\n    }"
        )
    return style + "\n  </style>"


def pane_frame(key: str, width: int, height: int, title: str, right: str,
               *, bar_h: int = 34) -> str:
    """Rounded pane: black body, macOS dot bar, travelling violet bar shine."""
    cy = bar_h / 2
    return "\n".join(
        [
            "  <defs>",
            f'    <clipPath id="{key}-bar"><rect x="0" y="0" width="{width}" height="{bar_h}"/></clipPath>',
            f'    <linearGradient id="{key}-shine" x1="0" y1="0" x2="1" y2="0">',
            f'      <stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/>',
            f'      <stop offset="0.5" stop-color="{ACCENT}" stop-opacity="0.14"/>',
            f'      <stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/>',
            "    </linearGradient>",
            "  </defs>",
            f'  <rect width="{width}" height="{height}" rx="16" fill="{PANEL}"/>',
            f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="15.5" '
            f'fill="none" stroke="{LINE}"/>',
            f'  <circle cx="24" cy="{cy:g}" r="4.5" fill="{RED}"/>',
            f'  <circle cx="40" cy="{cy:g}" r="4.5" fill="{AMBER}"/>',
            f'  <circle cx="56" cy="{cy:g}" r="4.5" fill="{GREEN}"/>',
            "  " + T(76, cy + 4, title, fill=MUTED, size=11),
            "  " + T(width - 16, cy + 4, right, fill=DIM, size=10.5, anchor="end", spacing=".06em"),
            f'  <path d="M0.5 {bar_h}H{width - 0.5}" stroke="{PANEL_INNER}" stroke-width="1"/>',
            f'  <g clip-path="url(#{key}-bar)"><rect class="shine" x="0" y="0" width="180" '
            f'height="{bar_h}" fill="url(#{key}-shine)"/></g>',
        ]
    )


class LCG:
    """The artboard's 32-bit linear congruential generator (fixed seeds only)."""

    def __init__(self, seed: int) -> None:
        self.state = seed & 0xFFFFFFFF

    def next(self) -> float:
        self.state = (self.state * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.state / 4294967296.0


# --------------------------------------------------------------------------- #
# 1. tmux status bar (960x30)
# --------------------------------------------------------------------------- #


def render_status() -> str:
    width, height = 960, 30
    body: list[str] = []
    style = media_style(
        "status", width,
        base=".cur{opacity:1}",
        motion=(
            ".cur{animation: status-cur 2.4s ease-in-out infinite}\n"
            "@keyframes status-cur{0%,100%{opacity:1}50%{opacity:.55}}"
        ),
    )
    body.append(style)
    body.append(
        f'  <path d="M0 {height} V12 A12 12 0 0 1 12 0 H948 A12 12 0 0 1 960 12 V{height} Z" '
        f'fill="{CHIP_BG}"/>'
    )
    body.append(
        f'  <path d="M0.5 {height} V12 A11.5 11.5 0 0 1 12 0.5 H948 A11.5 11.5 0 0 1 959.5 12 '
        f'V{height}" fill="none" stroke="{CHIP_BORDER}" stroke-width="1"/>'
    )
    # left window chip
    chip_x, chip_y, chip_w, chip_h = 12, 6, 70, 18
    body.append(
        f'  <rect x="{chip_x}" y="{chip_y}" width="{chip_w}" height="{chip_h}" rx="4" '
        f'fill="{ACCENT}"/>'
    )
    body.append("  " + T(chip_x + 7, 19, "alexbyxd", fill="#130a24", size=11.5, weight=700))
    # windows
    windows = [
        ("0:profile", CHIP_WIN, None, ""),
        ("1:fastfetch", CHIP_WIN, None, ""),
        ("2:stack *", "#ffffff", 700, " cur"),
        ("3:signals", CHIP_WIN, None, ""),
        ("4:ssh", CHIP_WIN, None, ""),
    ]
    x = 92.0
    for label, fill, weight, suffix in windows:
        body.append(
            "  " + T(x, 19, label, fill=fill, size=11.5, weight=weight, cls=f"mono{suffix}")
        )
        x += adv(11.5) * len(label) + 10
    # clock
    body.append(
        "  " + T(948, 19, "UTC-4 · Bolivia 🇧🇴 · 18:40", fill=CHIP_WIN, size=11.5, anchor="end")
    )
    return svg_doc(
        width, height,
        "tmux status bar — alexbyxd",
        "Violet tmux status bar with the window list 0:profile 1:fastfetch 2:stack * "
        "3:signals 4:ssh and the clock UTC-4 · Bolivia 🇧🇴 · 18:40.",
        "\n".join(body),
    )


# --------------------------------------------------------------------------- #
# 2. hero pane: ASCII particle morph + vim profile.yml (960x392)
# --------------------------------------------------------------------------- #

GW, GH, NPART = 46, 19, 170
PARTICLE_CHARS = ".:-=+*#%@·"
P_ROW_H = 14.3
P_COL_W = 6.6
FIELD_X = 47.2
FIELD_Y0 = 88.0
FIELD_CLIP = (40.0, 74.0, 318.0, 280.0)


def _blank() -> list[list[int]]:
    return [[0] * GW for _ in range(GH)]


def _rect(m, x0, y0, x1, y1):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if 0 <= y < GH and 0 <= x < GW:
                m[y][x] = 1


def _ring(m, cx, cy, rx, ry, thick):
    for y in range(GH):
        for x in range(GW):
            d = math.hypot((x - cx) / rx, (y - cy) / ry)
            if 1 - thick <= d <= 1:
                m[y][x] = 1


def _line(m, x0, y0, x1, y1, t=0):
    steps = math.ceil(math.hypot(x1 - x0, y1 - y0) * 2) or 1
    for s in range(steps + 1):
        x = round(x0 + (x1 - x0) * s / steps)
        y = round(y0 + (y1 - y0) * s / steps)
        for dy in range(-t, t + 1):
            for dx in range(-t, t + 1):
                yy, xx = y + dy, x + dx
                if 0 <= yy < GH and 0 <= xx < GW:
                    m[yy][xx] = 1


def _polyline(m, pts, t=0):
    for i in range(len(pts) - 1):
        _line(m, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], t=t)


def _fill_poly(m, pts):
    for y in range(GH):
        for x in range(GW):
            px, py = x + 0.5, y + 0.5
            inside = False
            j = len(pts) - 1
            for i in range(len(pts)):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                m[y][x] = 1


def _logo_nextjs(m):
    _ring(m, 23, 9, 14.2, 7.4, 0.26)
    _line(m, 15, 14, 31, 4)
    _line(m, 15, 4, 15, 14)


def _logo_docker(m):
    for cx, cy in [(12, 10), (17, 10), (22, 10), (27, 10), (15, 7), (20, 7), (25, 7), (20, 4)]:
        _rect(m, cx, cy, cx + 3, cy + 2)
    _rect(m, 8, 13, 34, 15)
    _rect(m, 10, 16, 31, 16)
    _rect(m, 35, 12, 38, 13)
    _rect(m, 38, 10, 41, 12)


def _logo_nestjs(m):
    _polyline(m, [(23, 0), (37, 5), (37, 13), (23, 18), (9, 13), (9, 5), (23, 0)])
    _polyline(m, [(23, 4), (32, 7), (32, 12), (23, 15), (14, 12), (14, 7), (23, 4)])
    _line(m, 23, 4, 23, 15, t=1)
    _line(m, 17, 13, 29, 6)


def _logo_laravel(m):
    _polyline(m, [(11, 5), (28, 5), (28, 15), (11, 15), (11, 5)])
    _polyline(m, [(19, 0), (35, 0), (35, 11), (19, 11), (19, 0)])
    _line(m, 11, 5, 19, 0)
    _line(m, 28, 5, 35, 0)
    _line(m, 28, 15, 35, 11)
    _line(m, 11, 15, 19, 11)
    _line(m, 11, 6, 28, 6)
    _line(m, 12, 15, 28, 15)
    _line(m, 19, 1, 35, 1)
    _line(m, 19, 11, 28, 5)
    _line(m, 28, 11, 35, 11)


def _logo_flutter(m):
    _fill_poly(m, [(26, 1), (34, 1), (20, 15), (12, 15)])
    _fill_poly(m, [(31, 10), (39, 10), (31, 18), (23, 18)])
    _fill_poly(m, [(33, 15), (41, 15), (41, 17), (38, 19), (29, 19)])


HERO_LOGOS = (
    ("next.js", _logo_nextjs),
    ("docker", _logo_docker),
    ("nest.js", _logo_nestjs),
    ("laravel", _logo_laravel),
    ("flutter", _logo_flutter),
)


def logo_cellsets() -> list[list[tuple[int, int]]]:
    sets = []
    for _, draw in HERO_LOGOS:
        m = _blank()
        draw(m)
        sets.append([(x, y) for y in range(GH) for x in range(GW) if m[y][x]])
    return sets


HERO_HOLD = 0.76  # share of each logo slot spent resting on the logo
DENSE_PARTICLE_CHARS = (("@", 0.24), ("%", 0.42), ("#", 0.82), ("+", 0.94), ("*", 1.0))


def particle_char(r: float) -> str:
    """Weighted glyph ramp: dense symbols so the logo silhouette reads solid."""
    for ch, ceiling in DENSE_PARTICLE_CHARS:
        if r < ceiling:
            return ch
    return "*"


def logo_targets(i: int) -> list[tuple[int, int]]:
    """One grid cell per logo for particle i: exact cell, no jitter.

    A row-major subsample spreads the 170 particles over the whole silhouette
    of every logo (each mask keeps at least NPART cells), so the glyph grid
    reads as the logo itself instead of a fuzzy cloud.
    """
    targets: list[tuple[int, int]] = []
    for cells in logo_cellsets():
        if len(cells) >= NPART:
            targets.append(cells[(i * len(cells)) // NPART])
        else:  # pragma: no cover - masks are kept >= NPART cells
            targets.append(cells[i % len(cells)])
    return targets


def hero_particles() -> str:
    """170 ASCII glyphs that spell each tech logo and glide between them.

    Base markup spells the next.js logo (logo 0); the SMIL animation adds the
    relative translate offsets of the following logos, holding ~3.9s per logo
    with a ~1.3s morph between them.
    """
    rng = LCG(170170)
    key_times: list[str] = []
    for k in range(len(HERO_LOGOS)):
        key_times.append(f"{k / 5:g}")
        key_times.append(f"{(k + HERO_HOLD) / 5:g}")
    key_times.append("1")
    kt = ";".join(key_times)

    out: list[str] = []
    for i in range(NPART):
        ch = particle_char(rng.next())
        targets = [
            (FIELD_X + cx * P_COL_W, FIELD_Y0 + cy * P_ROW_H)
            for cx, cy in logo_targets(i)
        ]
        bx, by = targets[0]
        values: list[str] = []
        for k in range(5):
            for _ in range(2):
                values.append(f"{targets[k][0] - bx:.1f},{targets[k][1] - by:.1f}")
        values.append("0,0")
        fill = ACCENT2 if i % 5 else ACCENT
        out.append(
            f'      <g><animateTransform attributeName="transform" type="translate" dur="30s" '
            f'repeatCount="indefinite" keyTimes="{kt}" values="{";".join(values)}"/>'
            + T(bx, by, ch, fill=fill, size=11)
            + "</g>"
        )
    return "\n".join(out)


def hero_morph_labels() -> str:
    """One `morph → <logo>` caption per slot, switched with SMIL opacity."""
    out: list[str] = []
    n = len(HERO_LOGOS)
    key_times = ";".join(f"{k / n:g}" for k in range(n))
    for j, (name, _) in enumerate(HERO_LOGOS):
        values = ";".join("1" if k == j else "0" for k in range(n))
        anim = (
            f'<animate attributeName="opacity" values="{values}" keyTimes="{key_times}" '
            f'dur="30s" calcMode="discrete" repeatCount="indefinite"/>'
        )
        out.append(
            "  "
            + T(
                26, 366, f"morph → {name}" + anim,
                fill=HOT, size=9.5, spacing=".08em", cls="mono up", raw=True,
                extra=f'opacity="{1 if j == 0 else 0}"',
            )
        )
    return "\n".join(out)


def hero_code_lines() -> list[str]:
    """The seven profile.yml lines, exact artboard copy, as tspans."""
    lines: list[str] = []
    # (key, value runs, comment runs)
    spec = [
        ("profile", [], []),
        ("name", [("Alex B. Castellon", "s")], [("# ", "c"), ("@Alexbyxd", "k"), (" · he/him", "c")]),
        ("role", [("Full Stack Developer", "s")], []),
        ("origin", [("Bolivia", "s"), (" 🇧🇴", None)], [("· UTC-4", "c")]),
        ("focus", [("Next.js · NestJS · Laravel · Django · Flutter", "v")], []),
        ("status", [("Building · Shipping · Always learning", "ok")], []),
        ("contact", [("/in/alex-baltazar-castellon", "s")], []),
    ]
    width = 10  # longest key + colon, padded so the values align at column 12
    for key, runs, comment in spec:
        if key == "profile":
            runs_text = span("profile", cls="k") + span(":", fill=TEXT)
        else:
            pad = " " * (width - (len(key) + 1))
            runs_text = (
                "  "
                + span(key, cls="k")
                + span(":" + pad, fill=TEXT)
                + "".join(
                    span(text, cls=cls) if cls else esc(text) for text, cls in runs
                )
            )
            if comment:
                runs_text += " " + "".join(
                    span(text, cls=cls) if cls else esc(text) for text, cls in comment
                )
        lines.append(runs_text)
    return lines


def render_hero() -> str:
    width, height = 960, 392
    bar_h = 34
    stage_x, stage_y, stage_w, stage_h = 16, 50, 366, 326
    rx = 398  # right column left edge
    code_x = 440
    code_first = 74
    line_h = 26.25
    status_top = height - 16 - 26

    css = media_style(
        "hero", width,
        base=(
            ".k{fill:#bc8cff}\n    .s{fill:#e9defc}\n    .c{fill:#6e7681}\n"
            "    .v{fill:#ffa657}\n    .ok{fill:#3fb950}\n    .cursor{opacity:1}"
        ),
        motion=(
            ".cursor{animation: hero-blink 1.1s steps(1) infinite}\n"
            "@keyframes hero-blink{0%,49%{opacity:1}50%,100%{opacity:0}}"
        ),
    )

    body: list[str] = [css]
    body.append("  <defs>")
    body.append(
        f'    <radialGradient id="hero-glow" cx="50%" cy="45%" r="70%">'
        f'<stop offset="0" stop-color="{ACCENT}" stop-opacity="0.12"/>'
        f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
    )
    body.append(
        f'    <clipPath id="hero-field"><rect x="{FIELD_CLIP[0]:g}" y="{FIELD_CLIP[1]:g}" '
        f'width="{FIELD_CLIP[2]:g}" height="{FIELD_CLIP[3]:g}"/></clipPath>'
    )
    body.append("  </defs>")
    body.append(pane_frame("hero", width, height, "vim profile.yml", "as of today"))
    # stage
    body.append(
        f'  <rect x="{stage_x}" y="{stage_y}" width="{stage_w}" height="{stage_h}" rx="6" '
        f'fill="{PANEL}"/>'
    )
    body.append(
        f'  <rect x="{stage_x}" y="{stage_y}" width="{stage_w}" height="{stage_h}" rx="6" '
        f'fill="url(#hero-glow)"/>'
    )
    body.append(
        f'  <rect x="{stage_x + 0.5}" y="{stage_y + 0.5}" width="{stage_w - 1}" '
        f'height="{stage_h - 1}" rx="5.5" fill="none" stroke="{PANEL_INNER}"/>'
    )
    body.append(
        "  " + T(26, 68, "visual.map", fill=ACCENT2, size=10, spacing=".14em", cls="mono up")
    )
    body.append(
        "  " + T(372, 68, "partycle morph", fill=DIM, size=10, spacing=".14em", anchor="end",
                 cls="mono up")
    )
    body.append(
        '  <g clip-path="url(#hero-field)">\n'
        + hero_particles()
        + "\n  </g>"
    )
    body.append(hero_morph_labels())
    body.append(
        "  " + T(372, 366, "particles 170 · tech morph", fill=DIM, size=9.5, spacing=".08em",
                 anchor="end", cls="mono up")
    )
    # profile.yml
    code_lines = hero_code_lines()
    for idx, raw in enumerate(code_lines, start=1):
        y = code_first + (idx - 1) * line_h
        body.append(
            "  " + T(426, y, str(idx), fill="#3f4a5a", size=12.5, anchor="end")
        )
        body.append(
            "  " + T(code_x, y, raw, fill=TEXT, size=12.5, raw=True,
                     extra='xml:space="preserve"')
        )
    contact_end = code_x + 41 * adv(12.5)
    body.append(
        f'  <rect class="cursor" x="{contact_end + 4:.1f}" y="{code_first + 6 * line_h - 11:.1f}" '
        f'width="8" height="13" fill="{ACCENT2}"/>'
    )
    # vim tildes fill the remaining height
    tilde_y = code_first + 6 * line_h + 12
    tilde_step = 18.7
    while tilde_y <= status_top - 10:
        body.append(
            "  " + T(rx + 13, tilde_y, "~", fill="#3b2a63", size=11, spacing=".12em")
        )
        tilde_y += tilde_step
    # vim statusline
    body.append(
        f'  <rect x="{rx}" y="{status_top}" width="{width - 16 - rx}" height="26" fill="#0a0d12"/>'
    )
    body.append(
        f'  <path d="M{rx} {status_top}H{width - 16}" stroke="{PANEL_INNER}" stroke-width="1"/>'
    )
    body.append(f'  <rect x="{rx}" y="{status_top}" width="56" height="26" fill="{ACCENT}"/>')
    body.append("  " + T(rx + 10, status_top + 17, "NORMAL", fill="#130a24", size=10,
                         weight=700, spacing=".06em"))
    body.append(f'  <rect x="{rx + 56}" y="{status_top}" width="86" height="26" fill="#161b22"/>')
    body.append("  " + T(rx + 66, status_top + 17, "profile.yml", fill="#cfd9e6", size=10))
    body.append("  " + T(rx + 154, status_top + 17, "utf-8 · yaml", fill=MUTED, size=10))
    body.append(
        "  " + T(width - 26, status_top + 17, "7L, 168B · 1:1", fill=DIM, size=10, anchor="end")
    )
    return svg_doc(
        width, height,
        "vim profile.yml — Alex Baltazar Castellon",
        "Tmux pane: an ASCII particle field morphing between the next.js, docker, nest.js, "
        "laravel and flutter logos beside profile.yml opened in vim with its NORMAL statusline.",
        "\n".join(body),
    )


# --------------------------------------------------------------------------- #
# 3. fastfetch pane: cmatrix + fastfetch + activity heatmap (960x280)
# --------------------------------------------------------------------------- #

RAIN_COLS, RAIN_ROWS = 24, 15
RAIN_FONT = 10.5
RAIN_COL_W = 6.3
RAIN_ROW_H = 13.65
RAIN_ROW0 = 60.0
RAIN_CLIP = (16.0, 50.0, 152.0, 206.0)
RAIN_GLYPHS = "abcdefghijklmnopqrstuvwxyz0123456789$#@%*+=|/"
RAIN_COLORS = ((TEXT, 1.0), (ACCENT, 0.85), ("#7c5cf0", 0.45))

HEAT_LEVELS = ("#141a22", "#33255e", "#523a91", "#7a58cc", "#b18cf5")


def rain_pattern() -> list[list[tuple[str, int]]]:
    """Deterministic 24x15 cmatrix grid: (glyph, kind) with kind 0 head .. 2 tail."""
    rng = LCG(0xC0FFEE)
    columns: list[list[tuple[str, int]]] = []
    for _ in range(RAIN_COLS):
        grid: list[tuple[str, int]] = [("", -1)] * RAIN_ROWS
        streaks = 2 if rng.next() < 0.7 else 1
        if streaks == 1:
            rng.next()
        for _ in range(streaks):
            head = int(rng.next() * RAIN_ROWS)
            length = 4 + int(rng.next() * 4)
            for t in range(length):
                row = head - t
                if 0 <= row < RAIN_ROWS:
                    glyph = RAIN_GLYPHS[int(rng.next() * len(RAIN_GLYPHS))]
                    kind = 0 if t == 0 else (1 if t < 3 else 2)
                    grid[row] = ("▓" if t == 0 else glyph, kind)
        columns.append(grid)
    return columns


def rain_markup() -> str:
    columns = rain_pattern()
    rng = LCG(0x5EA51DE)
    out: list[str] = []
    for c, grid in enumerate(columns):
        x = 16 + c * RAIN_COL_W
        dur = 2.8 + rng.next() * 2.6
        phase = rng.next() * dur
        pattern_h = RAIN_ROWS * RAIN_ROW_H
        rows: list[str] = []
        for k in range(RAIN_ROWS * 2):
            glyph, kind = grid[k % RAIN_ROWS]
            if kind < 0:
                continue
            fill, opacity = RAIN_COLORS[kind]
            y = RAIN_ROW0 + k * RAIN_ROW_H
            rows.append(
                f'<tspan x="{x:.1f}" y="{y:.1f}" fill="{fill}" fill-opacity="{opacity:g}">'
                f"{esc(glyph)}</tspan>"
            )
        out.append(
            f'    <g><animateTransform attributeName="transform" type="translate" '
            f'values="0 -{pattern_h:.2f};0 0" dur="{dur:.2f}s" begin="-{phase:.2f}s" '
            f'repeatCount="indefinite"/>'
            + T(x, RAIN_ROW0, "".join(rows), fill=ACCENT, size=RAIN_FONT, raw=True)
            + "</g>"
        )
    return "\n".join(out)


def heat_cells() -> list[tuple[int, int, int]]:
    """32 weeks x 7 days, the artboard's exact seeded level distribution."""
    rng = LCG(20231217)
    out: list[tuple[int, int, int]] = []
    for w in range(32):
        for d in range(7):
            r = rng.next()
            lvl = 0 if r < 0.42 else (1 if r < 0.68 else (2 if r < 0.84 else (3 if r < 0.95 else 4)))
            if d in (0, 6) and lvl > 2:
                lvl = 2
            out.append((w, d, lvl))
    return out


def render_fastfetch() -> str:
    width, height = 960, 280
    css = media_style(
        "ff", width,
        base=(
            ".tw{opacity:1}\n    .hshine{opacity:0}"
        ),
        motion=(
            ".tw{animation: ff-twinkle 2.6s ease-in-out infinite; animation-delay: var(--d)}\n"
            "@keyframes ff-twinkle{0%,100%{opacity:1}50%{opacity:.45}}\n"
            ".hshine{opacity:1;animation: ff-heat 5.5s linear infinite}\n"
            "@keyframes ff-heat{0%{transform:translateX(-84px)}100%{transform:translateX(435px)}}"
        ),
    )
    body: list[str] = [css]
    body.append("  <defs>")
    body.append(
        f'    <clipPath id="ff-rain"><rect x="{RAIN_CLIP[0]:g}" y="{RAIN_CLIP[1]:g}" '
        f'width="{RAIN_CLIP[2]:g}" height="{RAIN_CLIP[3]:g}"/></clipPath>'
    )
    body.append(
        '    <clipPath id="ff-heatclip"><rect x="593" y="84" width="351" height="77" rx="5"/></clipPath>'
    )
    body.append(
        f'    <linearGradient id="ff-heatgrad" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{ACCENT2}" stop-opacity="0"/>'
        f'<stop offset="0.5" stop-color="{ACCENT2}" stop-opacity="0.16"/>'
        f'<stop offset="1" stop-color="{ACCENT2}" stop-opacity="0"/></linearGradient>'
    )
    body.append("  </defs>")
    body.append(pane_frame("ff", width, height, "alex@dev — zsh — 120×36", "cmatrix --speed 4"))
    # rain
    body.append('  <g clip-path="url(#ff-rain)">\n' + rain_markup() + "\n  </g>")
    # fastfetch column
    body.append(
        "  " + T(236, 68, span("alex@dev", fill=ACCENT2, weight=700)
                 + span(" ", fill=TEXT)
                 + span("~", fill=DIM)
                 + span(" % ", fill=TEXT)
                 + span("fastfetch --system", fill="#ffffff", weight=700),
                 fill=TEXT, size=11.5, raw=True)
    )
    kv = (
        ("OS", "macOS 26.2 · arm64"),
        ("Host", "MacBook Pro · M4"),
        ("Shell", "zsh 5.9"),
        ("Uptime", "92 days, 4:12"),
        ("Brew", "214 packages"),
    )
    for idx, (k, v) in enumerate(kv):
        y = 96 + idx * 22.4
        body.append("  " + T(236, y, k, fill=DIM, size=11.5))
        body.append("  " + T(312, y, v, fill="#d8e3f0", size=11.5))
    body.append(
        "  " + T(236, 218, span("▸", fill=HOT)
                 + span(" build real systems ", fill="#ffffff")
                 + span("end-to-end", fill="#ffffff", weight=700),
                 fill="#ffffff", size=11.5, raw=True)
    )
    # heatmap card
    body.append(
        "  " + T(593, 68, span("alex@dev ~ %", fill=ACCENT2, weight=700)
                 + span(" ", fill=TEXT)
                 + span("gh activity", fill="#ffffff", weight=700)
                 + span(" --weeks 32", fill="#cfd9e6"),
                 fill="#cfd9e6", size=11.5, raw=True)
    )
    body.append(
        '  <rect x="593" y="84" width="351" height="77" rx="5" fill="#05070a" stroke="#161b22"/>'
    )
    cells: list[str] = []
    for w, d, lvl in heat_cells():
        x = 602 + w * 9
        y = 92 + d * 9
        if lvl >= 3:
            cells.append(
                f'<rect class="tw" x="{x}" y="{y}" width="7" height="7" rx="1" '
                f'fill="{HEAT_LEVELS[lvl]}" style="--d:{w * 0.07:.2f}s"/>'
            )
        else:
            cells.append(
                f'<rect x="{x}" y="{y}" width="7" height="7" rx="1" fill="{HEAT_LEVELS[lvl]}"/>'
            )
    body.append('  <g clip-path="url(#ff-heatclip)">')
    body.extend("    " + c for c in cells)
    body.append('    <rect class="hshine" x="593" y="84" width="84" height="77" fill="url(#ff-heatgrad)"/>')
    body.append("  </g>")
    body.append(
        "  " + T(593, 184, span("523", fill="#ffffff", weight=700)
                 + span(" contributions · since Nov 1, 2023", fill=DIM),
                 fill=DIM, size=10, raw=True)
    )
    # legend: less [5 cells] more
    body.append("  " + T(860, 184, "less", fill=DIM, size=10, anchor="end"))
    for i, color in enumerate(HEAT_LEVELS):
        body.append(
            f'  <rect x="{865 + i * 10}" y="177" width="7" height="7" rx="1" fill="{color}"/>'
        )
    body.append("  " + T(944, 184, "more", fill=DIM, size=10, anchor="end"))
    return svg_doc(
        width, height,
        "fastfetch — alex@dev zsh session",
        "Tmux pane with cmatrix character rain, a fastfetch system summary and a 32-week "
        "GitHub activity heatmap with 523 contributions since Nov 1, 2023.",
        "\n".join(body),
    )


# --------------------------------------------------------------------------- #
# 4. stack pane: install stream reusing download_bar.py (960x452)
# --------------------------------------------------------------------------- #

STACK_COPY = (
    (
        "frontend_ui",
        "Next.js · React · TypeScript · TailwindCSS · JavaScript",
        "Architecture: SSR · component-first",
    ),
    (
        "backend_engines",
        "NestJS · Laravel · Django · Python · PHP · Node.js",
        "Focus: Clean Hexagonal · REST/WS",
    ),
    (
        "mobile_apps",
        "Flutter · Dart · Android & iOS",
        "State: Bloc · Provider · Native Sync",
    ),
    (
        "data_storage",
        "PostgreSQL · MySQL · MongoDB · Redis · SQL Tuning & ORM",
        "Schema Design · Index Optimization",
    ),
    (
        "containers_ci",
        "Docker · GitHub Actions · Linux · Sentry · Git",
        "Multi-stage builds · Telemetry",
    ),
    (
        "learning_cloud",
        "AWS · GCP · Kubernetes · Terraform · Ansible",
        "Goal: Cloud Native & IaC",
    ),
)


def render_stack() -> str:
    width, height = 960, 452
    rows = download_bar.DEFAULT_ROWS
    css = media_style(
        "stack", width,
        base=".state{text-transform:uppercase;letter-spacing:.1em}",
    )
    body: list[str] = [css]
    body.append("  <style>\n" + download_bar.render_styles(rows) + "\n  </style>")
    body.append(pane_frame("stack", width, height, "stack-inspector · active", "v2.4.0 [PROD]"))
    body.append(
        "  " + T(30, 58, span("alex@dev:~$", fill=ACCENT2, weight=700)
                 + span(" stack", fill="#ffffff", weight=700)
                 + span(" --install --profile prod", fill=MUTED),
                 fill=MUTED, size=11.5, raw=True)
    )
    body.append(f'  <path d="M0.5 68H{width - 0.5}" stroke="{SEP}" stroke-width="1"/>')
    for i, (label, tools, note) in enumerate(STACK_COPY):
        row = rows[i]
        cy = 94 + i * 58
        state_color = OK if row.state == "installed" else HOT
        if i > 0:
            body.append(
                f'  <path d="M0.5 {cy - 27}H{width - 0.5}" stroke="{SEP}" stroke-width="1"/>'
            )
        body.append(f'  <g class="dl r{i}">')
        body.append(
            "    " + T(30, cy + 4, label, fill=ACCENT2, size=11.5, weight=700, spacing=".05em")
        )
        body.append(
            "    " + download_bar.render_download_bar(
                i, row, x=170.0, y=float(cy), pct_x=756.0, speed_x=848.0
            )
        )
        body.append(
            "    " + T(930, cy + 4, row.state, fill=state_color, size=10, anchor="end",
                       cls="mono state")
        )
        body.append("    " + T(30, cy + 22, tools, fill="#d8e3f0", size=11.5))
        body.append("    " + T(930, cy + 22, note, fill=DIM, size=10, anchor="end", spacing=".02em"))
        body.append("  </g>")
    body.append(f'  <path d="M0.5 420H{width - 0.5}" stroke="{SEP}" stroke-width="1"/>')
    body.append(
        "  " + T(30, 438, span("29 tools · pipeline: ", fill=DIM)
                 + span("READY", fill=OK, weight=600)
                 + span(" · security_scan: ", fill=DIM)
                 + span("PASSED", fill=OK, weight=600)
                 + span(" · runtime: PRODUCTION", fill=DIM),
                 fill=DIM, size=10.5, raw=True)
    )
    body.append("  " + T(930, 438, "zone: BOLIVIA-UTC-4", fill=DIM, size=10.5, anchor="end"))
    return svg_doc(
        width, height,
        "stack-inspector — install stream",
        "Tmux pane running stack --install --profile prod: six stack groups, each with its "
        "own animated CLI download bar that fills to 100% and reports installed or learning.",
        "\n".join(body),
    )


# --------------------------------------------------------------------------- #
# 5. signals pane: radars + flow metrics + language mix (960x592)
# --------------------------------------------------------------------------- #

LANG_RADAR_LABELS = ("javascript", "typescript", "dart", "python", "php", "c++", "vue")
LANG_RADAR_VALUES = (100.0, 27.5, 22.9, 16.1, 11.9, 3.2, 3.2)

FLOW_METRICS = (
    ("523", None, "contributions", "Nov 1, 2023 – present", False),
    ("422", None, "commits", None, False),
    ("51", None, "pull requests", None, False),
    ("18", None, "issues", None, False),
    ("2", None, "repos contributed", "last year", False),
    ("0", None, "stars earned", None, False),
    ("2", "days", "current streak", "Dec 17 – 18", True),
    ("9", "days", "longest streak", "Dec 1 – 9, 2023", False),
)

LANGS = (
    ("JavaScript", 79.37, "#f1e05a"),
    ("TypeScript", 6.01, "#3178c6"),
    ("CSS", 5.54, "#a074c4"),
    ("Dart", 4.18, "#00b4ab"),
    ("Python", 2.07, "#3572a5"),
    ("Blade", 1.29, "#f7523f"),
    ("PHP", 1.13, "#8a8fd6"),
    ("HTML", 0.42, "#e34c26"),
)

RADAR_R, RADAR_LR = 66.0, 86.0
RADAR_VIOLET = ("#a371f7", "#a371f7", "#a371f7")
RADAR_AMBER = ("#ffa657", "#ffa657", "#ffa657")


def fmt_val(v: float) -> str:
    return f"{v:g}"


def radar(cx: float, cy: float, labels, values, color: str, sweep_cls: str) -> list[str]:
    """One radar chart drawn directly in pane coordinates (absolute x/y)."""
    n = len(values)
    peak = max(values)
    angles = [-math.pi / 2 + i * 2 * math.pi / n for i in range(n)]

    def pt(a: float, r: float) -> tuple[float, float]:
        return (cx + math.cos(a) * r, cy + math.sin(a) * r)

    out: list[str] = []
    for k in (1.0, 0.66, 0.33):
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(a, RADAR_R * k) for a in angles))
        stroke = "#333a47" if k == 1.0 else "#1b2029"
        out.append(f'    <polygon points="{pts}" fill="none" stroke="{stroke}" stroke-width="1"/>')
    for a in angles:
        x, y = pt(a, RADAR_R)
        out.append(
            f'    <line x1="{cx:g}" y1="{cy:g}" x2="{x:.1f}" y2="{y:.1f}" stroke="#1b2029" '
            f'stroke-width="1"/>'
        )
    for i, a in enumerate(angles):
        lx, ly = pt(a, RADAR_LR)
        cos, sin = math.cos(a), math.sin(a)
        anchor = "start" if cos > 0.28 else ("end" if cos < -0.28 else "middle")
        ly += -8 if sin < -0.6 else (2 if sin > 0.6 else 3)
        out.append(
            "    " + T(lx, ly, labels[i], fill="#9aa7b4", size=9.5, anchor=anchor,
                       spacing=".02em", cls="mono rlabel")
        )
        out.append(
            "    " + T(lx, ly + 11, fmt_val(values[i]), fill="#ffffff", size=9.5, weight=700,
                       anchor=anchor, cls="mono rvalue")
        )
    dpts = [pt(angles[i], RADAR_R * v / peak) for i, v in enumerate(values)]
    dstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in dpts)
    out.append(
        f'    <polygon points="{dstr}" fill="{color}" fill-opacity="0.07" stroke="{color}" '
        f'stroke-width="5" stroke-linejoin="round" opacity="0.22"/>'
    )
    out.append(
        f'    <polygon class="area" points="{dstr}" fill="{color}" fill-opacity="0.30" '
        f'stroke="{color}" stroke-width="1.6" stroke-linejoin="round"/>'
    )
    for x, y in dpts:
        out.append(f'    <circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="#ffffff"/>')
    p0 = pt(-math.pi / 2 - 0.30, RADAR_R)
    p1 = pt(-math.pi / 2 + 0.30, RADAR_R)
    edge = pt(-math.pi / 2, RADAR_R)
    out.append(f'    <g class="sweep {sweep_cls}">')
    out.append(
        f'      <path d="M{cx:g} {cy:g} L{p0[0]:.1f} {p0[1]:.1f} '
        f'A{RADAR_R:g} {RADAR_R:g} 0 0 1 {p1[0]:.1f} {p1[1]:.1f} Z" fill="{color}" '
        f'fill-opacity="0.16"/>'
    )
    out.append(
        f'      <line x1="{cx:g}" y1="{cy:g}" x2="{edge[0]:.1f}" y2="{edge[1]:.1f}" '
        f'stroke="{color}" stroke-width="1.2" opacity="0.65"/>'
    )
    out.append("    </g>")
    return out


def load_skills() -> list[tuple[str, float]]:
    data = json.loads((ASSETS / "skills.json").read_text(encoding="utf-8"))
    return [(a["label"], float(a["value"])) for a in data["axes"]]


def render_signals() -> str:
    width, height = 960, 592
    skills = load_skills()
    names = [n for n, _ in skills]
    values = [v for _, v in skills]

    col1_cx, col2_cx, radar_cy = 248.0, 712.0, 188.0
    flow_top = 300.0
    footer_sep = 560.0
    body: list[str] = []
    css = media_style(
        "sig", width,
        base=(
            ".sweep-a{transform-origin: 248px 188px}\n"
            "    .sweep-b{transform-origin: 712px 188px}\n"
            "    .langshine{opacity:0}\n"
            "    .minifill{transform-box: fill-box; transform-origin: left center}"
        ),
        motion=(
            ".area{animation: sig-pulse 3.6s ease-in-out infinite}\n"
            "@keyframes sig-pulse{0%,100%{opacity:1}50%{opacity:.74}}\n"
            ".sweep{animation: sig-spin 7s linear infinite}\n"
            "@keyframes sig-spin{to{transform:rotate(360deg)}}\n"
            ".langshine{opacity:1;animation: sig-lang 3.6s linear infinite}\n"
            "@keyframes sig-lang{0%{transform:translateX(-95px)}100%{transform:translateX(440px)}}\n"
            ".minifill{animation: sig-grow .95s ease-out both; animation-delay: var(--d)}\n"
            "@keyframes sig-grow{from{transform:scaleX(0)}}"
        ),
        shine_dur=8.0,
    )
    body.append(css)
    body.append("  <defs>")
    body.append('    <clipPath id="sig-langclip"><rect x="496" y="336" width="432" height="16" rx="3"/></clipPath>')
    body.append(
        f'    <linearGradient id="sig-langgrad" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="#ffffff" stop-opacity="0"/>'
        f'<stop offset="0.5" stop-color="#ffffff" stop-opacity="0.35"/>'
        f'<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
    )
    body.append("  </defs>")
    body.append(
        pane_frame("sig", width, height, "$ git signals --radars --metrics alexbyxd",
                   "status: healthy")
    )
    # radar headings
    body.append("  " + T(32, 54, "fullstack skill radar", fill=ACCENT2, size=10.5,
                         spacing=".14em", cls="mono up"))
    body.append("  " + T(496, 54, "language mix radar", fill=ACCENT2, size=10.5,
                         spacing=".14em", cls="mono up"))
    body.append(f'  <path d="M480.5 44V{footer_sep:g}" stroke="{SEP}" stroke-width="1"/>')
    body.extend(radar(col1_cx, radar_cy, names, values, RADAR_VIOLET[0], "sweep-a"))
    body.extend(
        radar(col2_cx, radar_cy, LANG_RADAR_LABELS, LANG_RADAR_VALUES, RADAR_AMBER[0], "sweep-b")
    )
    body.append(f'  <path d="M0.5 {flow_top:g}H{width - 0.5}" stroke="{SEP}" stroke-width="1"/>')
    # flow metrics
    body.append("  " + T(32, 324, "flow metrics", fill=ACCENT2, size=10.5, spacing=".14em",
                         cls="mono up"))
    for idx, (num, unit, key, sub, hot) in enumerate(FLOW_METRICS):
        col = idx % 2
        row = idx // 2
        x = 32 + col * 225
        y0 = 356 + row * 54
        body.append(
            f'  <path d="M{x - 0.5:.1f} {y0 - 12:.1f}V{y0 + (27 if sub else 16):.1f}" '
            f'stroke="#161b22" stroke-width="1"/>'
        )
        num_fill = HOT if hot else "#ffffff"
        content = span(num, fill=num_fill, weight=700)
        if unit:
            content += span(f" {unit}", fill=MUTED, size=10, weight=600)
        body.append(
            "  " + T(x + 9, y0, content, fill=num_fill, size=17, weight=700, raw=True)
        )
        body.append("  " + T(x + 9, y0 + 14, key, fill=MUTED, size=9.5, spacing=".08em",
                             cls="mono up"))
        if sub:
            body.append("  " + T(x + 9, y0 + 25, sub, fill=DIM, size=9))
    # most used languages
    body.append("  " + T(496, 324, "most used languages", fill=ACCENT2, size=10.5,
                         spacing=".14em", cls="mono up"))
    body.append('  <rect x="496" y="336" width="432" height="16" rx="3" fill="#0a0d12" stroke="#1d2430"/>')
    body.append('  <g clip-path="url(#sig-langclip)">')
    seg_x = 496.0
    for name, pct, color in LANGS:
        seg_w = max(2.0, pct / 100.0 * 432.0)
        body.append(
            f'    <rect x="{seg_x:.1f}" y="336" width="{seg_w:.2f}" height="16" fill="{color}"/>'
        )
        seg_x += pct / 100.0 * 432.0
    body.append('    <rect class="langshine" x="496" y="336" width="95" height="16" fill="url(#sig-langgrad)"/>')
    body.append("  </g>")
    max_pct = LANGS[0][1]
    for idx, (name, pct, color) in enumerate(LANGS):
        col = idx % 2
        row = idx // 2
        cx = 496 + col * 226
        top = 366 + row * 34
        body.append(f'  <rect x="{cx}" y="{top}" width="8" height="8" rx="2" fill="{color}"/>')
        body.append("  " + T(cx + 17, top + 8, name, fill="#d8e3f0", size=10.5))
        body.append(
            "  " + T(cx + 206, top + 8, f"{pct:.2f}%", fill=MUTED, size=10.5, anchor="end")
        )
        body.append(
            f'  <rect x="{cx + 17}" y="{top + 12}" width="189" height="4" rx="2" fill="#10151c"/>'
        )
        ratio = max(3.0, pct / max_pct * 100.0)
        fill_w = ratio / 100.0 * 189.0
        body.append(
            f'  <rect class="minifill" x="{cx + 17}" y="{top + 12}" width="{fill_w:.1f}" '
            f'height="4" rx="2" fill="{color}" style="--d:{idx * 0.06:.2f}s"/>'
        )
    # footer
    body.append(
        f'  <path d="M0.5 {footer_sep:g}H{width - 0.5}" stroke="{SEP}" stroke-width="1"/>'
    )
    body.append(
        "  " + T(32, 578, span("signals: ", fill=DIM)
                 + span("fullstack_skill_radar", fill=ACCENT2)
                 + span(" · ", fill=DIM)
                 + span("language_stack_radar", fill=ACCENT2)
                 + span(" · ", fill=DIM)
                 + span("flow_metrics", fill=ACCENT2),
                 fill=DIM, size=10.5, raw=True)
    )
    body.append("  " + T(928, 578, "status: healthy", fill=OK, size=10.5, anchor="end"))
    return svg_doc(
        width, height,
        "git signals — radars and flow metrics",
        "Tmux pane with the fullstack skill radar from assets/skills.json, the language mix "
        "radar, eight flow metric cells and the most used languages composition bar.",
        "\n".join(body),
    )


# --------------------------------------------------------------------------- #
# 6. socials pane + the four standalone tiles
# --------------------------------------------------------------------------- #

SOCIALS = (
    {
        "key": "linkedin",
        "service": "LinkedIn",
        "path": "/in/alex-baltazar-castellon",
        "color": "#4aa3ff",
        "border": "#1b3a57",
        "icon": (
            '<path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 '
            '6-6z"/><rect x="2" y="9" width="4" height="12"/><circle cx="4" cy="4" r="2"/>'
        ),
    },
    {
        "key": "instagram",
        "service": "Instagram",
        "path": "@alexby_xdxd",
        "color": "#e1306c",
        "border": "#3a2030",
        "icon": (
            '<rect x="2" y="2" width="20" height="20" rx="5" ry="5"/>'
            '<path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/>'
            '<line x1="17.5" y1="6.5" x2="17.51" y2="6.5"/>'
        ),
    },
    {
        "key": "facebook",
        "service": "Facebook",
        "path": "/alex.baltazar.54",
        "color": "#4d9bff",
        "border": "#1b3252",
        "icon": '<path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/>',
    },
    {
        "key": "github",
        "service": "GitHub",
        "path": "@Alexbyxd",
        "color": "#e6edf3",
        "border": "#2b3140",
        "icon": (
            '<path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 '
            '6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 '
            '13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 '
            '3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"/>'
        ),
    },
)


def social_card(x: float, y: float, w: float, h: float, item: dict, rx: float = 8) -> list[str]:
    badge_x = x + 13
    badge_y = y + (h - 32) / 2
    center = y + h / 2
    return [
        f'  <rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" fill="{PANEL}" '
        f'stroke="#1d2430" stroke-width="1"/>',
        f'  <rect x="{badge_x:g}" y="{badge_y:g}" width="32" height="32" rx="7" fill="#0b0f15" '
        f'stroke="{item["border"]}"/>',
        f'  <svg x="{badge_x + 7:g}" y="{badge_y + 7:g}" width="18" height="18" '
        f'viewBox="0 0 24 24" fill="none" stroke="{item["color"]}" stroke-width="1.7" '
        f'stroke-linecap="round" stroke-linejoin="round">{item["icon"]}</svg>',
        "  " + T(x + 58, center - 4, item["service"], fill="#ffffff", size=11.5, weight=700),
        "  " + T(x + 58, center + 12, item["path"], fill=MUTED, size=10),
        "  " + T(x + w - 14, center + 4, "→", fill=DIM, size=12, anchor="end"),
    ]


def render_socials() -> str:
    # Pane header + ssh prompt only: the four clickable channel cards live as
    # separate assets/ws-tile-*.svg files so README can wrap each one in <a href>.
    width, height = 960, 108
    body: list[str] = []
    body.append(media_style("soc", width))
    body.append(pane_frame("soc", width, height, "$ ssh connect --socials", "4 hosts reachable"))
    body.append(
        "  " + T(16, 60, span("alex@dev", fill=ACCENT2, weight=700)
                 + span(" ", fill=TEXT)
                 + span("~", fill=DIM)
                 + span(" % ", fill=TEXT)
                 + span("ssh", fill="#ffffff", weight=700)
                 + span(" connect --socials", fill="#cfd9e6"),
                 fill="#cfd9e6", size=11.5, raw=True)
    )
    body.append(
        "  " + T(16, 82, span("resolving alexbyxd", fill=DIM)
                 + span(" [ok]", fill=OK)
                 + span(" · handshake", fill=DIM)
                 + span(" [ok]", fill=OK)
                 + span(" · channels", fill=DIM)
                 + span(" [4 open]", fill=OK),
                 fill=DIM, size=11.5, raw=True)
    )
    return svg_doc(
        width, height,
        "ssh connect --socials — Alex Baltazar Castellon",
        "Tmux pane header running ssh connect --socials: resolving alexbyxd, handshake ok and "
        "4 open channels; the four clickable channel tiles follow below the pane.",
        "\n".join(body),
    )


def render_tile(key: str) -> str:
    width, height = 430, 62
    item = next(t for t in SOCIALS if t["key"] == key)
    body: list[str] = []
    body.append(media_style("tile", 0))
    body.extend(social_card(0.5, 0.5, width - 1, height - 1, item, rx=9.5))
    return svg_doc(
        width, height,
        f"{item['service']} — {item['path']}",
        f"Social tile linking to {item['service']} {item['path']} with the brand icon, "
        f"service name and arrow.",
        "\n".join(body),
    )


# --------------------------------------------------------------------------- #
# assembly + CLI
# --------------------------------------------------------------------------- #


def render_all() -> dict[str, str]:
    assets: dict[str, str] = {
        "ws-status.svg": render_status(),
        "ws-hero.svg": render_hero(),
        "ws-fastfetch.svg": render_fastfetch(),
        "ws-stack.svg": render_stack(),
        "ws-signals.svg": render_signals(),
        "ws-socials.svg": render_socials(),
    }
    for item in SOCIALS:
        assets[f"ws-tile-{item['key']}.svg"] = render_tile(item["key"])
    return assets


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate the tmux workspace SVG assets (deterministic, stdlib only)."
    )
    parser.add_argument(
        "-o", "--output-dir", default=None,
        help=f"directory that receives every ws-*.svg asset (default: {ASSETS})",
    )
    args = parser.parse_args(argv)
    dest = Path(args.output_dir) if args.output_dir else ASSETS
    dest.mkdir(parents=True, exist_ok=True)
    for name, svg in render_all().items():
        path = dest / name
        path.write_text(svg, encoding="utf-8")
        print(f"wrote {path}  ({len(svg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
