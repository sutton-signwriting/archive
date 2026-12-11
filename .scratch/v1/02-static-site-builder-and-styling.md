# 02 Static site builder, semantic HTML, and modern CSS

Blocked by: 01
Status: ready-for-agent
Type: build

## Goal
Build the online static site generator (`PYTHONPATH=src python3 -m sw_archive build`) that compiles `content/` and `assets/` into `dist/` with exact `.html` URL parity, clean semantic HTML, a small modern mobile-first CSS stylesheet, accessible vanilla JS nav dropdowns, `sitemap.xml`, and `CNAME`.

## Acceptance criteria
- `python3 -m sw_archive build [--out dist]` compiles all 243 Markdown pages in `content/` into `dist/<slug>.html`.
- Emits clean semantic HTML5 with a single shared layout, top navbar from `content/nav.yaml`, mobile menu toggle and dropdowns in small vanilla JS (no Bootstrap, no jQuery, no Popper).
- Emits a single small modern CSS file (`assets/site.css`) preserving the mobile-first stacked button-list feel, readable typography, and clear focus states.
- Copies `assets/static/*` (`favicon.ico`, Google verification files) to `dist/` root and `assets/symbol-explorer/*.png` to `dist/assets/symbol-explorer/` (or `dist/` matching image references).
- Generates `dist/sitemap.xml` covering all built `.html` pages under `https://m.signwriting.org/` and `dist/CNAME` containing `m.signwriting.org`.
- Unit tests (`tests/test_builder.py`) verify all 243 pages exist in `dist/`, every internal `.html` link resolves to an existing file in `dist/`, `sitemap.xml` and `CNAME` are valid, and zero Bootstrap/jQuery/PHP references remain.
- Headless Chromium test verifies `index.html`, a library listing page, and a leaf PDF page render cleanly with working nav dropdowns at 320px and 1200px.

## Comments
