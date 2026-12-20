# Tmux tiling workspace — profile README redesign

Implement artboard `design/github-profile-redesign/01-tiling-workspace.html` in the profile's real stack:
deterministic Python-stdlib SVG assets under `assets/ws-*.svg` wired into `README.md` (dark-only GitHub profile).

## Specs

- **S1** — User-selected direction: "Terminal total, más vivo" (terminal/vim aesthetic in every section, each component with its own animation); structure "Fusionar stats + radares" (one signals block: radars + own metrics, no github-readme-stats / streak cards); theme "Solo dark"; animation "ASCII vivo en todas".
- **S2** — `design/github-profile-redesign/01-tiling-workspace.html` is the visual spec: violet tmux status bar (windows `0:profile 1:fastfetch 2:stack 3:signals 4:ssh`, clock `UTC-4 · Bolivia 🇧🇴 · 18:40`), panes with macOS window bar (red/amber/green dots) and the exact copy of each panel, palette `#a371f7 #bc8cff #ffa657 #3fb950 #8b949e #6e7681` on black.
- **S3** — Stack panel: rows with animated CLI download bar built by the reusable `scripts/download_bar.py` component; artboard copy (`$ stack --install --profile prod`, groups `frontend_ui backend_engines mobile_apps data_storage containers_ci learning_cloud`, states `installed`/`learning`, `29 tools · pipeline: READY · security_scan: PASSED · runtime: PRODUCTION`, `zone: BOLIVIA-UTC-4`).
- **S4** — Data: skill radar from `assets/skills.json`; language mix radar values `javascript 100, typescript 27.5, dart 22.9, python 16.1, php 11.9, c++ 3.2, vue 3.2`; flow metrics and most-used languages from the artboard (`523 / 422 / 51 / 18 / 2 / 0 / 2 days / 9 days`, `JavaScript 79.37% … HTML 0.42%`); 32-week heatmap; no invented data beyond the artboard.
- **S5** — Real stack: GitHub profile = README + SVGs in `assets/`. Stdlib-only deterministic scripts (`python3 scripts/workspace.py` writes the assets), unittest coverage in `scripts/test_workspace.py`, self-contained SVGs (no external URLs, system fonts, CSS/SMIL animations that work inside `<img>` on GitHub), dark only.

## Tasks

- T1 | S1-S5 | worker | `scripts/workspace.py`, `scripts/test_workspace.py`, `assets/ws-*.svg` | `762b59c` (commit 2)
- T2 | S2-S4 | parent | `README.md` switch + verification (chromium screenshots) | commit 3

Slice boundary: `f9c8992` artboards + download-bar component (~2865 authored lines, generated/spec content); `762b59c` workspace generator + tests + generated assets (6181 authored lines incl. generated SVG); commit 3 README switch + this document. Review slices by intent, not line count.

## Log

- L1 (user): "quiero que hagas un rediseño en mockcup de mi perfil de github te paso fotos [Image#1], [Image#2], [Image#3], [Image#4], [Image#5]. Quiero que me des un rediseño con animaciones y demas porque el primer componente si tiene aniamcion tipo ascii. Antes de hacer los mockups hazme preguntas"
- L2 (user answers): dirección "Terminal total, más vivo"; secciones "Fusionar stats + radares"; tema "Solo dark"; animación "ASCII vivo en todas".
- L3 (user design comments): nueva paleta violeta/ámbar en lugar de azul dominante; logos oficiales en socials; stack como install stream con barras de descarga CLI animadas y distintas por fila; hero con morph de partículas entre logos next.js/docker/nest.js/laravel/flutter; fastfetch con heatmap de actividad; perfil `profile.yml` lleno (tildes vim + statusline).
- L4 (user handoff): "Implement only one part ... 604c5e3631d9" — entregado `scripts/download_bar.py`, `scripts/test_download_bar.py`, `assets/stack-downloads.svg` (15 tests OK, screenshots headless). Commit `f9c8992` en rama `feat/tmux-workspace` (incluye artboards + componente).
- L5 (user handoff): "Implement the design artboard design/github-profile-redesign/01-tiling-workspace.html" — implementación completa del workspace en curso.
- L6 (evidence): `python3 scripts/workspace.py` escribe 10 assets; `python3 -m unittest scripts/test_workspace.py scripts/test_download_bar.py` → 40 tests OK; screenshots headless de cada asset y de la composición README (chromium) revisados: pane hero/fastfetch/stack/signals/socials/tiles correctos.
- L7 (decisiones): `ws-socials.svg` quedó como cabecera+prompt del panel (960×108) y las 4 tarjetas viven solo en `assets/ws-tile-*.svg` para que el README las envuelva en `<a href>` sin duplicar las cards. SMIL se usa solo donde CSS no alcanza (morph de partículas del hero y cmatrix), igual que `assets/whoami.svg`; el resto de la animación CSS está bajo `@media (prefers-reduced-motion: no-preference)` con el estado final como markup base. Los assets viejos (`banner-dark.svg`, `whoami.svg`, `tech-stack.svg`, `radar*.svg`) quedan sin referenciar y su regeneración en `.github/workflows/charts.yml` queda como follow-up.
- L8 (user fix): "en la parte de visual.map del primer componente debe formar el logo en ascii de las tecnologias" + "la barra de descarga que vaya un poco mas lento". Hecho: máscaras de logo con >= 170 celdas cada una (nest 176, laravel 177, flutter 212, next.js 172, docker 218), cada partícula cae en una celda exacta sin jitter con glifos densos `@%#+*`, hold de ~3.9 s por logo con morph de ~1.3 s, y caption `morph → <logo>` sincronizado por slot con SMIL opacity; `DEFAULT_ROWS` pasa a duraciones 3.80/4.60/3.40/5.20/4.20/6.00 s y delays 0.00–2.25 s. Verificado con 46 tests OK y hoja de contactos headless de los 5 logos (base next.js, docker, nest.js, laravel, flutter).
- L9 (user fix): "ve como estaba construido antes de el rediseño como hacia los logos eso no mas ponle" — `visual.map` ahora usa la misma técnica que el banner previo (`scripts/banner/generate.py`): 700 puntos muestreados del canal alfa de los PNG reales en `scripts/banner/logos/` (docker, nextdotjs, nestjs, laravel), pintados como paths de 1px con `animateTransform` sobre una línea de tiempo compartida (hold 3.6 s + transición 1.4 s, loop 23.6 s) y emparejados por ángulo para viajar coherente; captions `morph → docker/next.js/nest.js/laravel` por slot. Requiere Pillow (ya en `scripts/banner/requirements.txt`); ws-hero.svg pasa a ~249KB. Verificado con 47 tests OK y hoja de contactos headless de los 4 logos.
