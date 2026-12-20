#!/usr/bin/env python3
"""Tests for the tmux workspace asset generator (scripts/workspace.py).

Run: python3 -m unittest scripts/test_workspace.py -v

The suite covers the generated assets in assets/ws-*.svg: XML structure and
accessibility, byte-identical determinism against the generator, the exact
artboard copy of every pane, reduced-motion gating of every CSS animation, the
reuse of scripts/download_bar.py by the stack pane, the radar data against
assets/skills.json and S4, and a numeric geometry audit (explicit x/y on every
<text>, no out-of-bounds text, no colliding text boxes).
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ASSETS = SCRIPTS.parent / "assets"
sys.path.insert(0, str(SCRIPTS))

import download_bar  # noqa: E402
import workspace  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"
MEDIA = "@media (prefers-reduced-motion: no-preference)"
TRANSLATE = re.compile(r"translate\(\s*(-?[\d.]+)[ ,]+(-?[\d.]+)\s*\)")

ASSET_SIZES = {
    "ws-status.svg": (960, 30),
    "ws-hero.svg": (960, 392),
    "ws-fastfetch.svg": (960, 280),
    "ws-stack.svg": (960, 452),
    "ws-signals.svg": (960, 592),
    "ws-socials.svg": (960, 108),
    "ws-tile-linkedin.svg": (430, 62),
    "ws-tile-instagram.svg": (430, 62),
    "ws-tile-facebook.svg": (430, 62),
    "ws-tile-github.svg": (430, 62),
}

EXPECTED_COPY = {
    "ws-status.svg": [
        "alexbyxd",
        "0:profile",
        "1:fastfetch",
        "2:stack *",
        "3:signals",
        "4:ssh",
        "UTC-4 · Bolivia 🇧🇴 · 18:40",
    ],
    "ws-hero.svg": [
        "vim profile.yml",
        "as of today",
        "visual.map",
        "partycle morph",
        "morph → docker",
        "particles 700 · tech morph",
        "profile:",
        "name:     Alex B. Castellon # @Alexbyxd · he/him",
        "role:     Full Stack Developer",
        "origin:   Bolivia 🇧🇴 · UTC-4",
        "focus:    Next.js · NestJS · Laravel · Django · Flutter",
        "status:   Building · Shipping · Always learning",
        "contact:  /in/alex-baltazar-castellon",
        "NORMAL",
        "profile.yml",
        "utf-8 · yaml",
        "7L, 168B · 1:1",
    ],
    "ws-fastfetch.svg": [
        "alex@dev — zsh — 120×36",
        "cmatrix --speed 4",
        "fastfetch --system",
        "OS",
        "macOS 26.2 · arm64",
        "Host",
        "MacBook Pro · M4",
        "Shell",
        "zsh 5.9",
        "Uptime",
        "92 days, 4:12",
        "Brew",
        "214 packages",
        "▸ build real systems end-to-end",
        "gh activity --weeks 32",
        "523 contributions · since Nov 1, 2023",
        "less",
        "more",
    ],
    "ws-stack.svg": [
        "stack-inspector · active",
        "v2.4.0 [PROD]",
        "alex@dev:~$ stack --install --profile prod",
        "frontend_ui",
        "backend_engines",
        "mobile_apps",
        "data_storage",
        "containers_ci",
        "learning_cloud",
        "installed",
        "learning",
        "Next.js · React · TypeScript · TailwindCSS · JavaScript",
        "Architecture: SSR · component-first",
        "NestJS · Laravel · Django · Python · PHP · Node.js",
        "Focus: Clean Hexagonal · REST/WS",
        "Flutter · Dart · Android & iOS",
        "State: Bloc · Provider · Native Sync",
        "PostgreSQL · MySQL · MongoDB · Redis · SQL Tuning & ORM",
        "Schema Design · Index Optimization",
        "Docker · GitHub Actions · Linux · Sentry · Git",
        "Multi-stage builds · Telemetry",
        "AWS · GCP · Kubernetes · Terraform · Ansible",
        "Goal: Cloud Native & IaC",
        "29 tools · pipeline: READY · security_scan: PASSED · runtime: PRODUCTION",
        "zone: BOLIVIA-UTC-4",
    ],
    "ws-signals.svg": [
        "$ git signals --radars --metrics alexbyxd",
        "status: healthy",
        "fullstack skill radar",
        "language mix radar",
        "flow metrics",
        "most used languages",
        "523",
        "contributions",
        "Nov 1, 2023 – present",
        "422",
        "commits",
        "51",
        "pull requests",
        "18",
        "issues",
        "2",
        "repos contributed",
        "last year",
        "0",
        "stars earned",
        "2 days",
        "current streak",
        "Dec 17 – 18",
        "9 days",
        "longest streak",
        "Dec 1 – 9, 2023",
        "JavaScript",
        "79.37%",
        "TypeScript",
        "6.01%",
        "CSS",
        "5.54%",
        "Dart",
        "4.18%",
        "Python",
        "2.07%",
        "Blade",
        "1.29%",
        "PHP",
        "1.13%",
        "HTML",
        "0.42%",
        "signals: fullstack_skill_radar · language_stack_radar · flow_metrics",
    ],
    "ws-socials.svg": [
        "$ ssh connect --socials",
        "4 hosts reachable",
        "alex@dev ~ % ssh connect --socials",
        "resolving alexbyxd [ok] · handshake [ok] · channels [4 open]",
    ],
    "ws-tile-linkedin.svg": ["LinkedIn", "/in/alex-baltazar-castellon", "→"],
    "ws-tile-instagram.svg": ["Instagram", "@alexby_xdxd", "→"],
    "ws-tile-facebook.svg": ["Facebook", "/alex.baltazar.54", "→"],
    "ws-tile-github.svg": ["GitHub", "@Alexbyxd", "→"],
}

LANG_RADAR_S4 = [
    ("javascript", "100"),
    ("typescript", "27.5"),
    ("dart", "22.9"),
    ("python", "16.1"),
    ("php", "11.9"),
    ("c++", "3.2"),
    ("vue", "3.2"),
]

LANG_MIX = [
    ("JavaScript", 79.37, "#f1e05a"),
    ("TypeScript", 6.01, "#3178c6"),
    ("CSS", 5.54, "#a074c4"),
    ("Dart", 4.18, "#00b4ab"),
    ("Python", 2.07, "#3572a5"),
    ("Blade", 1.29, "#f7523f"),
    ("PHP", 1.13, "#8a8fd6"),
    ("HTML", 0.42, "#e34c26"),
]

FLOW_METRICS = [
    ("523", "contributions", "Nov 1, 2023 – present"),
    ("422", "commits", None),
    ("51", "pull requests", None),
    ("18", "issues", None),
    ("2", "repos contributed", "last year"),
    ("0", "stars earned", None),
    ("2 days", "current streak", "Dec 17 – 18"),
    ("9 days", "longest streak", "Dec 1 – 9, 2023"),
]

TILE_EXPECTATIONS = {
    "ws-tile-linkedin.svg": ("#4aa3ff", "#1b3a57", "/in/alex-baltazar-castellon"),
    "ws-tile-instagram.svg": ("#e1306c", "#3a2030", "@alexby_xdxd"),
    "ws-tile-facebook.svg": ("#4d9bff", "#1b3252", "/alex.baltazar.54"),
    "ws-tile-github.svg": ("#e6edf3", "#2b3140", "@Alexbyxd"),
}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def strip_media_block(css: str) -> str:
    """Return CSS with every prefers-reduced-motion media block removed."""
    while True:
        start = css.find(MEDIA)
        if start == -1:
            return css
        depth = 0
        i = css.find("{", start)
        end = -1
        for j in range(i, len(css)):
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
                if depth == 0:
                    end = j
                    break
        if end == -1:
            raise AssertionError("unbalanced media query braces in stylesheet")
        css = css[:start] + css[end + 1 :]


def all_text(root: ET.Element) -> str:
    """Text of every <text> element, tspan runs concatenated back together."""
    return "\n".join("".join(t.itertext()) for t in root.iter(f"{SVG}text"))


def style_text(root: ET.Element) -> str:
    return "\n".join(s.text or "" for s in root.iter(f"{SVG}style"))


def caption(root: ET.Element, tag: str) -> str:
    el = root.find(f"{SVG}{tag}")
    return (el.text or "") if el is not None else ""


def _text_boxes(root: ET.Element):
    """Every <text> as (x0, y0, x1, y1, clipped, element).

    Handles the translate transforms our generator emits and lays tspan runs
    out sequentially when they do not carry their own x/y.
    """
    boxes = []

    def walk(el, dx, dy, clipped):
        transform = el.get("transform")
        if transform:
            match = TRANSLATE.fullmatch(transform.strip())
            if not match:
                raise AssertionError(f"unexpected transform in asset: {transform!r}")
            dx += float(match.group(1))
            dy += float(match.group(2))
        clipped = clipped or el.get("clip-path") is not None
        if el.tag == f"{SVG}text":
            size0 = float(el.get("font-size") or 11)
            y0 = float(el.get("y"))
            x_pen = float(el.get("x"))
            runs = []
            tspans = list(el.findall(f"{SVG}tspan"))
            if tspans:
                pen = x_pen
                for sp in tspans:
                    size = float(sp.get("font-size") or size0)
                    txt = sp.text or ""
                    explicit_x = sp.get("x")
                    explicit_y = sp.get("y")
                    x = float(explicit_x) if explicit_x is not None else pen
                    y = float(explicit_y) if explicit_y is not None else y0
                    anchor = "start" if explicit_x is not None else (el.get("text-anchor") or "start")
                    runs.append((x, y, size, txt, anchor))
                    pen = x + len(txt) * 0.6 * size
            else:
                runs.append(
                    (x_pen, y0, size0, "".join(el.itertext()), el.get("text-anchor") or "start")
                )
            xs0, xs1, ys0, ys1 = [], [], [], []
            for x, y, size, txt, anchor in runs:
                w = len(txt) * 0.6 * size
                if anchor == "middle":
                    a, b = x - w / 2, x + w / 2
                elif anchor == "end":
                    a, b = x - w, x
                else:
                    a, b = x, x + w
                xs0.append(a + dx)
                xs1.append(b + dx)
                ys0.append(y - 0.8 * size + dy)
                ys1.append(y + 0.2 * size + dy)
            boxes.append((min(xs0), min(ys0), max(xs1), max(ys1), clipped, el))
            return
        for child in el:
            walk(child, dx, dy, clipped)

    walk(root, 0.0, 0.0, False)
    return boxes


def parse_radar_pairs(root: ET.Element) -> list[tuple[str, str]]:
    """(label, value) pairs from the radar charts, in document order."""
    pairs = []
    pending = None
    for el in root.iter(f"{SVG}text"):
        cls = (el.get("class") or "").split()
        text = "".join(el.itertext())
        if "rlabel" in cls:
            pending = text
        elif "rvalue" in cls:
            assert pending is not None, "rvalue without a preceding rlabel"
            pairs.append((pending, text))
            pending = None
    return pairs


# --------------------------------------------------------------------------- #
# tests
# --------------------------------------------------------------------------- #


class DeterminismTest(unittest.TestCase):
    def test_generator_is_deterministic(self):
        first = workspace.render_all()
        second = workspace.render_all()
        self.assertEqual(first, second, "two generator runs must be byte-identical")
        self.assertEqual(list(first), list(ASSET_SIZES))

    def test_committed_assets_match_generator_output(self):
        for name, svg in workspace.render_all().items():
            path = ASSETS / name
            self.assertTrue(path.exists(), f"missing asset {path}; run python3 scripts/workspace.py")
            self.assertEqual(
                path.read_text(encoding="utf-8"), svg,
                f"{name} is stale; run python3 scripts/workspace.py",
            )

    def test_cli_writes_every_asset_to_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "workspace.py"), "-o", tmp],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            written = sorted(p.name for p in Path(tmp).glob("*.svg"))
            self.assertEqual(written, sorted(ASSET_SIZES))
            for name in ASSET_SIZES:
                self.assertEqual(
                    (Path(tmp) / name).read_text(encoding="utf-8"),
                    (ASSETS / name).read_text(encoding="utf-8"),
                )


class DocumentTest(unittest.TestCase):
    def test_every_asset_is_wellformed_with_expected_size(self):
        for name, (w, h) in ASSET_SIZES.items():
            with self.subTest(asset=name):
                text = (ASSETS / name).read_text(encoding="utf-8")
                root = ET.fromstring(text)
                self.assertEqual(root.tag, f"{SVG}svg")
                self.assertEqual(root.get("width"), str(w))
                self.assertEqual(root.get("height"), str(h))
                self.assertEqual(root.get("viewBox"), f"0 0 {w} {h}")

    def test_root_role_title_and_desc(self):
        for name in ASSET_SIZES:
            with self.subTest(asset=name):
                root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
                self.assertEqual(root.get("role"), "img")
                self.assertEqual(root.get("aria-labelledby"), "title desc")
                self.assertTrue(caption(root, "title").strip())
                self.assertTrue(caption(root, "desc").strip())

    def test_no_external_urls_images_scripts_or_foreign_objects(self):
        for name in ASSET_SIZES:
            with self.subTest(asset=name):
                raw = (ASSETS / name).read_text(encoding="utf-8")
                body = raw.replace('xmlns="http://www.w3.org/2000/svg"', "")
                self.assertNotIn("http://", body)
                self.assertNotIn("https://", body)
                self.assertNotIn("<image", body)
                self.assertNotIn("foreignObject", body)
                self.assertNotIn("<script", body)
                self.assertNotIn("xlink:href", body)
                self.assertNotIn("href=", body)


class CopyTest(unittest.TestCase):
    def test_required_artboard_copy_is_present(self):
        for name, strings in EXPECTED_COPY.items():
            root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
            text = all_text(root)
            for needle in strings:
                with self.subTest(asset=name, copy=needle):
                    self.assertIn(needle, text)


class MotionTest(unittest.TestCase):
    ANIMATED = [n for n in ASSET_SIZES if not n.startswith("ws-tile-")]

    def test_css_animations_live_inside_no_preference_media_query(self):
        for name in self.ANIMATED:
            with self.subTest(asset=name):
                root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
                css = style_text(root)
                self.assertIn(MEDIA, css, f"{name} needs a reduced-motion media query")
                base = strip_media_block(css)
                self.assertNotIn("@keyframes", base)
                self.assertNotIn("animation", base)

    def test_motion_media_query_actually_carries_keyframes(self):
        for name in self.ANIMATED:
            with self.subTest(asset=name):
                root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
                css = style_text(root)
                motion = css[css.index(MEDIA):]
                self.assertIn("@keyframes", motion)
                self.assertIn("animation", motion)

    def test_smil_only_where_css_cannot_do_it(self):
        allowed = {"ws-hero.svg", "ws-fastfetch.svg"}
        for name in ASSET_SIZES:
            with self.subTest(asset=name):
                root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
                smil = [
                    el.tag for el in root.iter()
                    if el.tag.replace(SVG, "") in {"animate", "animateTransform", "animateMotion", "set"}
                ]
                if name in allowed:
                    self.assertTrue(smil, f"{name} should use SMIL motion")
                else:
                    self.assertEqual(smil, [], f"{name} must not use SMIL")

    def test_base_markup_renders_the_readable_end_state(self):
        hero = (ASSETS / "ws-hero.svg").read_text(encoding="utf-8")
        self.assertIn("morph → docker", hero)
        root = ET.fromstring(hero)
        boxes = _text_boxes(root)
        field = next(
            g for g in root.iter(f"{SVG}g") if g.get("clip-path") == "url(#hero-field)"
        )
        dots = [
            el for el in field.iter(f"{SVG}path")
            if re.fullmatch(r"M[\d.]+ [\d.]+h1", el.get("d") or "")
        ]
        self.assertEqual(len(dots), workspace.NPART, "hero base field spells the docker logo")
        stack = (ASSETS / "ws-stack.svg").read_text(encoding="utf-8")
        for i in range(6):
            self.assertIn(f'class="mono spd r{i}" fill="#6e7681" font-size="11" opacity="0"', stack)
            self.assertIn(f'class="mono done r{i}" fill="#3fb950" font-size="11" opacity="1"', stack)
        self.assertIn('transform="translate(0,-280)"', stack)
        signals = (ASSETS / "ws-signals.svg").read_text(encoding="utf-8")
        self.assertIn(".langshine{opacity:0}", signals)

    def test_hero_particle_field_stays_inside_its_clip(self):
        root = ET.fromstring((ASSETS / "ws-hero.svg").read_text(encoding="utf-8"))
        clip = None
        for cp in root.iter(f"{SVG}clipPath"):
            if cp.get("id") == "hero-field":
                rect = cp.find(f"{SVG}rect")
                clip = tuple(float(rect.get(k)) for k in ("x", "y", "width", "height"))
        self.assertIsNotNone(clip, "hero field clipPath missing")
        x0, y0, w, h = clip
        field = next(
            g for g in root.iter(f"{SVG}g") if g.get("clip-path") == "url(#hero-field)"
        )
        dots = []
        for el in field.iter(f"{SVG}path"):
            match = re.fullmatch(r"M([\d.]+) ([\d.]+)h1", el.get("d") or "")
            self.assertIsNotNone(match, f"unexpected particle path {el.get('d')}")
            dots.append((float(match.group(1)), float(match.group(2))))
        self.assertEqual(len(dots), workspace.NPART)
        for bx, by in dots:
            with self.subTest(x=bx, y=by):
                self.assertGreaterEqual(bx, x0 - 1)
                self.assertLessEqual(bx, x0 + w + 1)
                self.assertGreaterEqual(by, y0 - 1)
                self.assertLessEqual(by, y0 + h + 1)


class HeroLogoFieldTest(unittest.TestCase):
    """The hero field samples the real logo PNGs, like the pre-redesign banner."""

    def setUp(self):
        self.raw = (ASSETS / "ws-hero.svg").read_text(encoding="utf-8")
        self.root = ET.fromstring(self.raw)
        self.field = next(
            g for g in self.root.iter(f"{SVG}g")
            if g.get("clip-path") == "url(#hero-field)"
        )
        self.paths = list(self.field.iter(f"{SVG}path"))
        self.base = []
        for el in self.paths:
            match = re.fullmatch(r"M([\d.]+) ([\d.]+)h1", el.get("d") or "")
            self.assertIsNotNone(match, f"unexpected particle path {el.get('d')}")
            self.base.append((float(match.group(1)), float(match.group(2))))

    def test_logo_sources_are_the_shared_png_icons(self):
        self.assertEqual(
            workspace.hero_logo_names(), ["docker", "next.js", "nest.js", "laravel"]
        )
        for _, filename in workspace.HERO_LOGO_SOURCES:
            with self.subTest(icon=filename):
                self.assertTrue((workspace.HERO_LOGO_DIR / filename).exists())

    def test_every_base_dot_sits_on_a_visible_pixel_of_the_logo_png(self):
        from PIL import Image

        with Image.open(workspace.HERO_LOGO_DIR / workspace.HERO_LOGO_SOURCES[0][1]) as raw:
            alpha = raw.convert("LA").getchannel("A")
        w, h = alpha.size
        px = alpha.load()
        scale = workspace.HERO_LOGO_SIZE / max(w, h)
        ox = workspace.HERO_FIELD_CX - w * scale / 2.0
        oy = workspace.HERO_FIELD_CY - h * scale / 2.0
        self.assertEqual(len(self.base), workspace.NPART)
        for x, y in self.base:
            col = round((x - ox) / scale)
            row = round((y - oy) / scale)
            with self.subTest(x=x, y=y):
                self.assertTrue(0 <= col < w and 0 <= row < h)
                self.assertGreater(px[col, row], 120, "dot must come from the logo silhouette")

    def test_base_dots_are_dense_and_inside_the_field(self):
        x0, y0, w, h = workspace.FIELD_CLIP
        self.assertEqual(len(self.base), workspace.NPART)
        self.assertEqual(len(set(self.base)), workspace.NPART, "each dot owns one pixel")
        for x, y in self.base:
            with self.subTest(x=x, y=y):
                self.assertGreaterEqual(x, x0)
                self.assertLessEqual(x, x0 + w)
                self.assertGreaterEqual(y, y0)
                self.assertLessEqual(y, y0 + h)

    def test_sets_hold_angle_sorted_pixels_for_every_logo(self):
        sets = workspace.hero_logo_sets()
        self.assertEqual(len(sets), len(workspace.HERO_LOGO_SOURCES))
        for name, points in zip(workspace.hero_logo_names(), sets):
            with self.subTest(logo=name):
                self.assertEqual(len(points), workspace.NPART)
                self.assertEqual(len(set(points)), workspace.NPART)
                axes = [
                    (
                        math.atan2(p[1] - workspace.HERO_FIELD_CY, p[0] - workspace.HERO_FIELD_CX),
                        math.hypot(p[0] - workspace.HERO_FIELD_CX, p[1] - workspace.HERO_FIELD_CY),
                    )
                    for p in points
                ]
                self.assertEqual(axes, sorted(axes))

    def test_shared_timeline_holds_and_transitions_between_the_four_logos(self):
        times, frames = workspace.hero_timeline()
        self.assertEqual(frames, [0, 0, 1, 1, 2, 2, 3, 3, 0, 0])
        self.assertEqual(times[0], 0.0)
        self.assertAlmostEqual(times[-1], 23.6)
        key_times = ";".join(workspace._fraction(t / times[-1]) for t in times)
        for el in self.paths:
            anim = el.find(f"{SVG}animateTransform")
            self.assertIsNotNone(anim)
            self.assertEqual(anim.get("keyTimes"), key_times)
            self.assertEqual(len(anim.get("values").split(";")), len(times))
            self.assertEqual(anim.get("dur"), "23.6s")
            self.assertEqual(anim.get("type"), "translate")

    def test_morph_caption_names_the_logo_on_screen(self):
        names = workspace.hero_logo_names()
        for name in names:
            self.assertIn(f"morph → {name}", self.raw)
        self.assertEqual(self.raw.count("morph → "), len(names))
        opacity_anims = [
            el for el in self.root.iter(f"{SVG}animate")
            if el.get("attributeName") == "opacity"
        ]
        self.assertEqual(len(opacity_anims), len(names))
        _, frames = workspace.hero_timeline()
        for j, anim in enumerate(opacity_anims):
            with self.subTest(label=names[j]):
                expected = ";".join("1" if f == j else "0" for f in frames)
                self.assertEqual(anim.get("values"), expected)
                self.assertEqual(anim.get("calcMode"), "discrete")


class StackReuseTest(unittest.TestCase):
    def setUp(self):
        self.raw = (ASSETS / "ws-stack.svg").read_text(encoding="utf-8")
        self.root = ET.fromstring(self.raw)
        self.css = style_text(self.root)
        self.rows = download_bar.DEFAULT_ROWS

    def test_reuses_download_bar_stylesheet_verbatim(self):
        self.assertTrue(
            download_bar.render_styles(self.rows) in self.css,
            "ws-stack.svg must embed render_styles(DEFAULT_ROWS) unmodified",
        )

    def test_every_row_is_wrapped_for_the_r_i_selectors(self):
        for i in range(len(self.rows)):
            with self.subTest(row=i):
                self.assertIn(f'<g class="dl r{i}">', self.raw)
                self.assertIn(f"@keyframes r{i}pct", self.css)
                self.assertIn(f"@keyframes r{i}spd", self.css)
                self.assertIn(f"@keyframes r{i}done", self.css)
                for k in range(self.rows[i].track_chars):
                    self.assertIn(f"@keyframes r{i}c{k}", self.css)

    def test_rows_have_distinct_duration_delay_and_speed(self):
        durations, delays = [], []
        for i, row in enumerate(self.rows):
            match = re.search(
                rf"\.r{i} \.pct{{animation: r{i}pct ([\d.]+)s steps\(20, end\) ([\d.]+)s infinite}}",
                self.css,
            )
            self.assertIsNotNone(match, f"row {i} counter animation missing")
            durations.append(float(match.group(1)))
            delays.append(float(match.group(2)))
            self.assertIn(
                f'<text class="mono spd r{i}"', self.raw
            )
            self.assertIn(f">{row.speed}</text>", self.raw)
        self.assertEqual(durations, [r.duration for r in self.rows])
        self.assertEqual(delays, [r.delay for r in self.rows])
        self.assertEqual(len(set(durations)), 6)
        self.assertEqual(len(set(delays)), 6)
        self.assertEqual(len({r.speed for r in self.rows}), 6)
        self.assertEqual([r.state for r in self.rows], ["installed"] * 5 + ["learning"])

    def test_state_colours_match_the_artboard(self):
        for i, row in enumerate(self.rows):
            color = "#3fb950" if row.state == "installed" else "#ffa657"
            with self.subTest(row=i):
                self.assertIn(f'fill="{color}"', self.raw)
                self.assertIn(
                    f'<text class="mono state" x="930.0" y="{94 + i * 58 + 4}.0" fill="{color}" '
                    f'font-size="10" text-anchor="end">{row.state}</text>',
                    self.raw,
                )


class RadarDataTest(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring((ASSETS / "ws-signals.svg").read_text(encoding="utf-8"))
        self.raw = (ASSETS / "ws-signals.svg").read_text(encoding="utf-8")
        self.pairs = parse_radar_pairs(self.root)

    def test_skill_radar_matches_assets_skills_json(self):
        data = json.loads((ASSETS / "skills.json").read_text(encoding="utf-8"))
        expected = [(a["label"], f"{float(a['value']):g}") for a in data["axes"]]
        self.assertEqual(expected, [("Frontend", "88"), ("Backend APIs", "92"), ("Databases", "85"),
                                    ("Mobile (Flutter)", "78"), ("DevOps & Cloud", "55"),
                                    ("System Design", "80")])
        self.assertEqual(self.pairs[: len(expected)], expected)

    def test_language_radar_matches_s4(self):
        self.assertEqual(self.pairs[6:], LANG_RADAR_S4)

    def test_flow_metrics_cells(self):
        labels = [t for t in ("".join(e.itertext()) for e in self.root.iter(f"{SVG}text"))]
        joined = "\n".join(labels)
        for number, key, sub in FLOW_METRICS:
            with self.subTest(metric=key):
                self.assertIn(number, labels)
                self.assertIn(key, labels)
                if sub:
                    self.assertIn(sub, labels)
        self.assertEqual(len(FLOW_METRICS), 8)
        self.assertIn("flow metrics", joined)

    def test_language_mix_segments_and_chips(self):
        for name, pct, color in LANG_MIX:
            with self.subTest(lang=name):
                self.assertIn(f">{name}<", self.raw)
                self.assertIn(f">{pct:.2f}%<", self.raw)
                self.assertIn(f'fill="{color}"', self.raw)
        self.assertEqual(len(LANG_MIX), 8)
        self.assertIn("class=\"area\"", self.raw)
        self.assertIn("class=\"sweep sweep-a\"", self.raw)
        self.assertIn("class=\"sweep sweep-b\"", self.raw)


class SocialsAndTilesTest(unittest.TestCase):
    def test_tiles_carry_the_expected_handles_and_brand_colours(self):
        for name, (color, border, handle) in TILE_EXPECTATIONS.items():
            with self.subTest(asset=name):
                raw = (ASSETS / name).read_text(encoding="utf-8")
                root = ET.fromstring(raw)
                self.assertEqual(root.get("width"), "430")
                self.assertEqual(root.get("height"), "62")
                self.assertIn(handle, all_text(root))
                self.assertIn(f'stroke="{color}"', raw)
                self.assertIn(f'stroke="{border}"', raw)
                icon = [el for el in root.iter(f"{SVG}svg") if el.get("viewBox") == "0 0 24 24"]
                self.assertEqual(len(icon), 1, "tile needs exactly one Feather-style icon")
                self.assertTrue(list(icon[0]), "icon must contain its vector shapes")

    def test_socials_pane_defers_channel_cards_to_the_clickable_tiles(self):
        # README wraps each ws-tile-*.svg in <a href>, so the header pane must not
        # duplicate the four cards nor embed any link or icon of its own.
        raw = (ASSETS / "ws-socials.svg").read_text(encoding="utf-8")
        root = ET.fromstring(raw)
        icons = [el for el in root.iter(f"{SVG}svg") if el.get("viewBox") == "0 0 24 24"]
        self.assertEqual(icons, [])
        self.assertNotIn("href", raw)
        text = all_text(root)
        for service in ("LinkedIn", "Instagram", "Facebook", "GitHub"):
            self.assertNotIn(service, text)
        for name in TILE_EXPECTATIONS:
            tile = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
            tile_icons = [el for el in tile.iter(f"{SVG}svg") if el.get("viewBox") == "0 0 24 24"]
            self.assertEqual(len(tile_icons), 1, f"{name} must carry its brand icon")


class GeometryTest(unittest.TestCase):
    def test_every_text_element_has_explicit_x_and_y(self):
        for name in ASSET_SIZES:
            root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
            texts = list(root.iter(f"{SVG}text"))
            self.assertTrue(texts, f"{name} has no text")
            for el in texts:
                with self.subTest(asset=name, text="".join(el.itertext())[:30]):
                    self.assertIsNotNone(el.get("x"), "text without x")
                    self.assertIsNotNone(el.get("y"), "text without y")

    def test_text_boxes_stay_inside_the_canvas(self):
        for name, (w, h) in ASSET_SIZES.items():
            root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
            for x0, y0, x1, y1, clipped, el in _text_boxes(root):
                if clipped:
                    continue
                with self.subTest(asset=name, text="".join(el.itertext())[:30]):
                    self.assertGreaterEqual(x0, -0.6)
                    self.assertLessEqual(x1, w + 0.6)
                    self.assertGreaterEqual(y0, -0.6)
                    self.assertLessEqual(y1, h + 0.6)

    def test_text_boxes_do_not_collide(self):
        """No two visible base-state text elements may overlap."""
        for name in ASSET_SIZES:
            root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
            visible = [
                box for box in _text_boxes(root)
                if not box[4] and (box[5].get("opacity") or "1") != "0"
            ]
            for i, a in enumerate(visible):
                for b in visible[i + 1:]:
                    overlap_x = min(a[2], b[2]) - max(a[0], b[0])
                    overlap_y = min(a[3], b[3]) - max(a[1], b[1])
                    if overlap_x > 1.0 and overlap_y > 1.0:
                        self.fail(
                            f"{name}: text collision between "
                            f"{''.join(a[5].itertext())[:30]!r} and "
                            f"{''.join(b[5].itertext())[:30]!r} "
                            f"({overlap_x:.1f}x{overlap_y:.1f}px)"
                        )


if __name__ == "__main__":
    unittest.main()
