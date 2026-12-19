#!/usr/bin/env python3
"""
download_bar.py - reusable animated CLI download-bar component as SVG. Stdlib only.

The profile is dark-only. Every row animates its own download: block cells fill
one by one, a percentage counter rolls 0% -> 100%, the transfer speed shows
while fetching and switches to "done" when the bar is full. Rows differ in
duration, delay and speed, so no two bars run together.

Usage:
    python3 scripts/download_bar.py                    # writes assets/stack-downloads.svg
    python3 scripts/download_bar.py -o out/other.svg

Reuse inside another SVG: embed the CSS from render_styles(rows) and the markup
from render_download_bar(index, row, x=..., y=..., pct_x=..., speed_x=...).

Accessibility: the end state (full bar, 100%, "done") is the static/base
rendering; every animation lives inside
`@media (prefers-reduced-motion: no-preference)`, so reduced-motion users and
renderers without CSS animation see the completed bar.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

# ----------------------------------------------------------------------------
# geometry constants shared by the component and the specimen card
# ----------------------------------------------------------------------------
ACCENT = "#bc8cff"
ACCENT_DIM = "#7a4fd6"
HOT = "#ffa657"
OK = "#3fb950"
TEXT = "#f2f2f7"
MUTED = "#98989d"
DIM = "#6e7681"
CELL_EMPTY = "#1c222b"
BRACKET = "#3a4150"
SEPARATOR = "#141920"

CELL_W = 12.0
GAP = 2.6
PITCH = CELL_W + GAP
CELL_H = 10.0
TRACK_CHARS = 30

# horizontal slots inside the 960-wide specimen card (mono glyph ~6.6px at 11px)
LABEL_X = 30.0
BAR_X = 170.0
PCT_X = 756.0
SPEED_X = 848.0
STATE_X = 930.0
MIN_GAP = 20.0

PCT_STEPS = 21          # labels 0%, 5%, ..., 100%
PCT_LINE_H = 14
DONE_AT = 72            # % of the animation cycle where the download completes

MONO_FONT = (
    "ui-monospace, SFMono-Regular, Menlo, Consolas, \"Fira Code\", monospace"
)


@dataclass(frozen=True)
class BarRow:
    """One row of the download stream: label, state, speed and its own timing."""

    label: str
    state: str = "installed"
    speed: str = "24.6 MB/s"
    duration: float = 2.6
    delay: float = 0.0
    track_chars: int = TRACK_CHARS


# Six stack groups, each with its own duration, delay and transfer speed.
DEFAULT_ROWS: tuple[BarRow, ...] = (
    BarRow("frontend_ui", "installed", "18.4 MB/s", 2.40, 0.00),
    BarRow("backend_engines", "installed", "22.1 MB/s", 2.95, 0.28),
    BarRow("mobile_apps", "installed", "14.8 MB/s", 2.15, 0.56),
    BarRow("data_storage", "installed", "31.6 MB/s", 3.35, 0.84),
    BarRow("containers_ci", "installed", "27.3 MB/s", 2.65, 1.12),
    BarRow("learning_cloud", "learning", "11.2 MB/s", 3.80, 1.40),
)

DEFAULT_OUTPUT = Path(__file__).resolve().parent.parent / "assets" / "stack-downloads.svg"


def _pct_offset(steps: int = PCT_STEPS, line_h: int = PCT_LINE_H) -> int:
    return (steps - 1) * line_h


def render_styles(rows: Sequence[BarRow], steps: int = PCT_STEPS, line_h: int = PCT_LINE_H) -> str:
    """CSS for the rows. Motion rules stay inside the no-preference media query."""
    offset = _pct_offset(steps, line_h)
    out: list[str] = [f".mono{{font-family: {MONO_FONT}}}"]
    out.append("@media (prefers-reduced-motion: no-preference){")
    for i, row in enumerate(rows):
        dur = f"{row.duration}s"
        delay = f"{row.delay}s"
        n = row.track_chars
        # percentage counter rolls 0% -> 100% during 0..DONE_AT, then holds
        # steps-1 gaps over (steps-1)*line_h px: every step lands exactly on a label
        out.append(
            f".r{i} .pct{{animation: r{i}pct {dur} steps({steps - 1}, end) {delay} infinite}}"
        )
        out.append(
            f"@keyframes r{i}pct{{0%{{transform:translateY(0)}}"
            f"{DONE_AT}%{{transform:translateY(-{offset}px)}}"
            f"100%{{transform:translateY(-{offset}px)}}}}"
        )
        # transfer speed shows while fetching, then hands over to "done"
        out.append(f".r{i} .spd{{animation: r{i}spd {dur} {delay} infinite}}")
        out.append(
            f"@keyframes r{i}spd{{0%,{DONE_AT - 0.01:.2f}%{{opacity:1}}"
            f"{DONE_AT}%,100%{{opacity:0}}}}"
        )
        out.append(f".r{i} .done{{animation: r{i}done {dur} {delay} infinite}}")
        out.append(
            f"@keyframes r{i}done{{0%,{DONE_AT - 0.01:.2f}%{{opacity:0}}"
            f"{DONE_AT}%,100%{{opacity:1}}}}"
        )
        # block cells switch on one at a time across 0..DONE_AT
        for k in range(n):
            t = DONE_AT * (k + 1) / n
            out.append(f".r{i} .c{k}{{animation: r{i}c{k} {dur} {delay} infinite}}")
            out.append(
                f"@keyframes r{i}c{k}{{0%,{t - 0.03:.2f}%{{opacity:0}}"
                f"{t:.2f}%,100%{{opacity:1}}}}"
            )
    out.append("}")
    return "\n".join(out)


def render_download_bar(
    index: int,
    row: BarRow,
    *,
    x: float,
    y: float,
    pct_x: float,
    speed_x: float,
    track_chars: int | None = None,
    steps: int = PCT_STEPS,
    line_h: int = PCT_LINE_H,
) -> str:
    """Animated download bar for one row: [blocks] percentage speed/done.

    (x, y) is the left edge of the opening bracket and the vertical center of
    the bar. Base markup renders the completed state; render_styles() adds the
    motion for motion-enabled readers.
    """
    n = row.track_chars if track_chars is None else track_chars
    cells_x = x + 10
    cells_y = y - CELL_H / 2
    track_end = cells_x + n * PITCH - GAP
    offset = _pct_offset(steps, line_h)

    parts: list[str] = []
    parts.append(f'<defs><clipPath id="pctclip-{index}">'
                 f'<rect x="{pct_x - 26:.1f}" y="{y - 11:.1f}" width="52" height="{line_h}"/>'
                 f'</clipPath></defs>')
    # brackets
    parts.append(
        f'<path d="M {x + 6:.1f},{y - 10:.1f} h -4 v 20 h 4" fill="none" '
        f'stroke="{BRACKET}" stroke-width="1.4" stroke-linecap="round"/>'
    )
    parts.append(
        f'<path d="M {track_end + 5:.1f},{y - 10:.1f} h 4 v 20 h -4" fill="none" '
        f'stroke="{BRACKET}" stroke-width="1.4" stroke-linecap="round"/>'
    )
    # empty track cells + fill cells (fill cells animate on top of the track)
    for k in range(n):
        cx = cells_x + k * PITCH
        parts.append(
            f'<rect class="cell rest" x="{cx:.1f}" y="{cells_y:.1f}" width="{CELL_W}" '
            f'height="{CELL_H}" rx="1.5" fill="{CELL_EMPTY}"/>'
        )
    for k in range(n):
        cx = cells_x + k * PITCH
        parts.append(
            f'<rect class="cell fill r{index} c{k}" x="{cx:.1f}" y="{cells_y:.1f}" '
            f'width="{CELL_W}" height="{CELL_H}" rx="1.5" fill="{ACCENT}"/>'
        )
    # percentage roll: 21 labels clipped to a single line, base state shows 100%
    labels = "".join(
        f'<text class="mono" fill="{TEXT}" font-size="11" font-weight="700" '
        f'text-anchor="middle" x="0" y="{i * line_h}">{i * 100 // (steps - 1)}%</text>'
        for i in range(steps)
    )
    parts.append(
        f'<g clip-path="url(#pctclip-{index})">'
        f'<g transform="translate({pct_x:.1f},{y:.1f})">'
        f'<g class="pct r{index}" transform="translate(0,-{offset})">{labels}</g>'
        f"</g></g>"
    )
    # transfer speed (hidden at the end) and the done label (visible at the end)
    parts.append(
        f'<text class="mono spd r{index}" fill="{DIM}" font-size="11" opacity="0" '
        f'y="{y + 4:.1f}" x="{speed_x:.1f}" text-anchor="end">{row.speed}</text>'
    )
    parts.append(
        f'<text class="mono done r{index}" fill="{OK}" font-size="11" opacity="1" '
        f'y="{y + 4:.1f}" x="{speed_x:.1f}" text-anchor="end">done</text>'
    )
    return "".join(parts)


def render_svg(rows: Iterable[BarRow] | None = None, *, width: int = 960) -> str:
    """Standalone specimen card: one animated download bar per stack group."""
    rows = tuple(DEFAULT_ROWS if rows is None else rows)
    n = len(rows)

    top_bar = 58
    cmd_y = 84
    row_top = 116
    row_h = 38
    height = row_top + max(n - 1, 0) * row_h + 58

    label_x = LABEL_X
    bar_x = BAR_X
    pct_x = PCT_X
    speed_x = SPEED_X
    state_x = STATE_X

    body: list[str] = []
    for i, row in enumerate(rows):
        cy = row_top + i * row_h
        if i > 0:
            body.append(
                f'<path d="M {label_x} {cy - row_h / 2:.1f} H {state_x}" '
                f'stroke="{SEPARATOR}" stroke-width="1"/>'
            )
        state_color = OK if row.state == "installed" else HOT
        body.append(f'<g class="dl r{i}">')
        body.append(
            f'<text class="mono" fill="{ACCENT}" font-size="11.5" font-weight="700" '
            f'x="{label_x}" y="{cy + 4:.1f}">{row.label}</text>'
        )
        body.append(
            render_download_bar(i, row, x=bar_x, y=cy, pct_x=pct_x, speed_x=speed_x)
        )
        body.append(
            f'<text class="mono" fill="{state_color}" font-size="11" text-anchor="end" '
            f'x="{state_x}" y="{cy + 4:.1f}">{row.state}</text>'
        )
        body.append("</g>")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title desc">
  <title id="title">Stack download bars — Alex Baltazar Castellon</title>
  <desc id="desc">Six animated CLI download bars, one per stack category; each row runs its own percentage counter and transfer speed, then reports 100% done.</desc>
  <style>
{render_styles(rows)}
  </style>

  <rect width="{width}" height="{height}" rx="16" fill="#000000"/>
  <rect x="8" y="8" width="{width - 16}" height="{height - 16}" rx="12" fill="#000000" stroke="#3a3a3c" stroke-width="2"/>

  <path d="M8 {top_bar}H{width - 8}" stroke="#3a3a3c" stroke-width="1.5"/>
  <circle cx="34" cy="29" r="5.5" fill="#FF5F57"/>
  <circle cx="53" cy="29" r="5.5" fill="#FEBC2E"/>
  <circle cx="72" cy="29" r="5.5" fill="#28C840"/>
  <text class="mono" x="100" y="34" fill="{MUTED}" font-size="13">alexbyxd@dev  ·  stack-inspector  ·  active</text>
  <rect x="823" y="18" width="108" height="22" rx="4" fill="#000000" stroke="#3a3a3c"/>
  <text class="mono" x="877" y="33" fill="{MUTED}" font-size="10.5" text-anchor="middle">v2.4.0 [PROD]</text>

  <text class="mono" x="{label_x}" y="{cmd_y}" fill="{MUTED}" font-size="12" xml:space="preserve"><tspan fill="{ACCENT}" font-weight="700">alex@dev:~$</tspan><tspan fill="{TEXT}" font-weight="700"> stack</tspan><tspan fill="{MUTED}"> --install --profile prod</tspan></text>

  {"".join(body)}
</svg>
"""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the animated CLI download-bar SVG.")
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help=f"output SVG path (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args(argv)
    dest = Path(args.output) if args.output else DEFAULT_OUTPUT
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(render_svg(), encoding="utf-8")
    print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
