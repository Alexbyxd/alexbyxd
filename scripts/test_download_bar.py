#!/usr/bin/env python3
"""Tests for the reusable animated CLI download-bar component (scripts/download_bar.py).

Run: python3 -m unittest scripts/test_download_bar.py -v
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import download_bar  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"
ROW_LABELS = [
    "frontend_ui",
    "backend_engines",
    "mobile_apps",
    "data_storage",
    "containers_ci",
    "learning_cloud",
]


def strip_media_block(css: str) -> str:
    """Return CSS with the prefers-reduced-motion media block removed."""
    start = css.find("@media (prefers-reduced-motion: no-preference)")
    if start == -1:
        return css
    depth = 0
    i = css.find("{", start)
    for j in range(i, len(css)):
        if css[j] == "{":
            depth += 1
        elif css[j] == "}":
            depth -= 1
            if depth == 0:
                return css[:start] + css[j + 1 :]
    raise AssertionError("unbalanced media query braces in stylesheet")


class DefaultRowsTest(unittest.TestCase):
    def test_six_stack_rows_all_distinct(self):
        rows = download_bar.DEFAULT_ROWS
        self.assertEqual([r.label for r in rows], ROW_LABELS)
        self.assertEqual(len({r.duration for r in rows}), 6, "durations must be unique per row")
        self.assertEqual(len({r.delay for r in rows}), 6, "delays must be unique per row")
        self.assertEqual(len({r.speed for r in rows}), 6, "transfer speeds must be unique per row")
        self.assertEqual(
            [r.state for r in rows],
            ["installed"] * 5 + ["learning"],
        )

    def test_download_bars_run_at_reading_pace(self):
        rows = download_bar.DEFAULT_ROWS
        self.assertTrue(all(r.duration >= 3.4 for r in rows), "bars slowed down for readability")
        self.assertEqual([r.delay for r in rows], sorted(r.delay for r in rows))
        self.assertGreaterEqual(rows[-1].delay, 1.0)


class ComponentMarkupTest(unittest.TestCase):
    def setUp(self):
        self.row = download_bar.BarRow(
            label="quality_gate", state="installed", speed="12.5 MB/s", duration=1.75, delay=0.4
        )
        self.fragment = download_bar.render_download_bar(
            0, self.row, x=170, y=120, pct_x=790, speed_x=868, track_chars=12
        )

    def test_renders_block_cells_and_brackets(self):
        self.assertEqual(self.fragment.count('class="cell '), 12 * 2)  # rest + fill layers
        self.assertEqual(self.fragment.count("<path"), 2)  # the two bracket strokes
        self.assertIn("quality_gate", download_bar.render_svg([self.row]))

    def test_percentage_counter_counts_up_to_hundred(self):
        expected = [f"{p}%" for p in range(0, 101, 5)]
        positions = [self.fragment.find(label) for label in expected]
        self.assertTrue(all(p != -1 for p in positions), "every 0%..100% label present")
        self.assertEqual(positions, sorted(positions), "labels are stacked in ascending order")

    def test_speed_and_done_share_the_bar_baseline(self):
        # both labels sit on the row baseline (not at the SVG origin)
        self.assertIn('opacity="0" y="124.0"', self.fragment)
        self.assertIn('opacity="1" y="124.0"', self.fragment)
        self.assertIn('>12.5 MB/s<', self.fragment)
        self.assertIn('>done<', self.fragment)

    def test_base_state_is_completed_end_state(self):
        # reduced motion / no animation support must render the finished bar
        self.assertIn('class="mono spd r0" fill="#6e7681" font-size="11" opacity="0"', self.fragment)
        self.assertIn('class="mono done r0" fill="#3fb950" font-size="11" opacity="1"', self.fragment)
        self.assertIn('transform="translate(0,-280)"', self.fragment)


class StylesTest(unittest.TestCase):
    def setUp(self):
        self.css = download_bar.render_styles(download_bar.DEFAULT_ROWS)

    def test_animations_only_inside_no_preference_media(self):
        base = strip_media_block(self.css)
        self.assertNotIn("@keyframes", base, "keyframes must live inside the motion media query")
        self.assertNotIn("animation:", base, "no animation may run when motion is reduced")
        self.assertIn("@media (prefers-reduced-motion: no-preference)", self.css)

    def test_every_row_animates_its_own_cells_and_counter(self):
        for i, row in enumerate(download_bar.DEFAULT_ROWS):
            for k in range(row.track_chars):
                self.assertIn(f"@keyframes r{i}c{k}", self.css)
                self.assertIn(f".r{i} .c{k}", self.css)
            self.assertIn(f"@keyframes r{i}pct", self.css)
            self.assertIn(f"@keyframes r{i}spd", self.css)
            self.assertIn(f"@keyframes r{i}done", self.css)
            self.assertIn(f".r{i} .pct{{animation: r{i}pct {row.duration}s steps(20, end) {row.delay}s infinite", self.css)

    def test_percentage_roll_steps_land_on_label_lines(self):
        # 21 labels, 20 gaps, pitch 14px -> 280px total, so steps(20) never
        # lands between two labels (which would smear two percentages).
        self.assertEqual(download_bar._pct_offset(download_bar.PCT_STEPS, download_bar.PCT_LINE_H), 280)
        self.assertEqual(download_bar.PCT_STEPS - 1, 20)
        self.assertIn(
            "@keyframes r0pct{0%{transform:translateY(0)}72%{transform:translateY(-280px)}100%{transform:translateY(-280px)}}",
            self.css,
        )

    def test_fill_completes_before_cycle_end(self):
        done_at = download_bar.DONE_AT
        self.assertTrue(0 < done_at < 100)
        last_cell = download_bar.DEFAULT_ROWS[0].track_chars - 1
        # last cell turns on exactly at DONE_AT
        self.assertIn(
            f"@keyframes r0c{last_cell}{{0%,{done_at - 0.03:.2f}%{{opacity:0}}{done_at:.2f}%,100%{{opacity:1}}}}",
            self.css,
        )
        # counter and done/speed switch hold from DONE_AT to the end of the cycle
        self.assertIn(f"{done_at}%,100%{{opacity:1}}", self.css)


class DocumentTest(unittest.TestCase):
    def setUp(self):
        self.text = download_bar.render_svg()
        self.root = ET.fromstring(self.text)

    def test_accessible_standalone_svg(self):
        self.assertEqual(self.root.tag, f"{SVG_NS}svg")
        self.assertEqual(self.root.get("role"), "img")
        self.assertTrue(self.root.findtext(f"{SVG_NS}title"))
        self.assertTrue(self.root.findtext(f"{SVG_NS}desc"))
        self.assertIsNotNone(self.root.get("viewBox"))

    def test_every_stack_row_is_present(self):
        for i, label in enumerate(ROW_LABELS):
            self.assertIn(f">{label}<", self.text)
            self.assertIn(f'class="dl r{i}"', self.text)
        self.assertIn(f">{download_bar.DEFAULT_ROWS[-1].state}<", self.text)

    def test_percent_speed_and_state_slots_do_not_collide(self):
        glyph = 6.6  # mono advance at font-size 11
        pct_left, pct_right = download_bar.PCT_X - 13.2, download_bar.PCT_X + 13.2
        speed_left, speed_right = download_bar.SPEED_X - 9 * glyph, download_bar.SPEED_X
        state_left = download_bar.STATE_X - 9 * glyph
        self.assertGreaterEqual(speed_left - pct_right, 12)
        self.assertGreaterEqual(state_left - speed_right, download_bar.MIN_GAP)
        self.assertGreater(download_bar.BAR_X, download_bar.LABEL_X)
        self.assertLess(pct_left, download_bar.STATE_X)

    def test_styles_define_one_set_of_keyframes_per_row(self):
        for i in range(len(ROW_LABELS)):
            self.assertIn(f".r{i} .pct", self.text)


class CliTest(unittest.TestCase):
    def test_writes_asset_to_output_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "stack-downloads.svg"
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "download_bar.py"), "-o", str(out)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out.exists())
            ET.fromstring(out.read_text(encoding="utf-8"))
            self.assertIn(str(out), proc.stdout)

    def test_committed_asset_matches_generator(self):
        asset = SCRIPTS.parent / "assets" / "stack-downloads.svg"
        self.assertTrue(asset.exists(), "run python3 scripts/download_bar.py -o assets/stack-downloads.svg")
        self.assertEqual(asset.read_text(encoding="utf-8"), download_bar.render_svg())


if __name__ == "__main__":
    unittest.main()
