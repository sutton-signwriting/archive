# v1 Specification: sutton-signwriting/archive (`m.signwriting.org` rewrite)

## Goal
Rewrite `m.signwriting.org` into a clean, contributor-friendly static site repository (`sutton-signwriting/archive`) that:
1. Stores all 243 content pages as Markdown with YAML frontmatter under `content/` (plus `content/nav.yaml` and the 31 symbol-explorer PNGs under `assets/symbol-explorer/`).
2. Builds clean, mobile-first semantic HTML + small modern CSS + tiny vanilla JS with exact `.html` URL parity, auto-generated `sitemap.xml`, `CNAME`, and offline-capable client-side search.
3. Publishes automatically to `m.signwriting.org` via GitHub Actions and GitHub Pages on push to `main`.
4. Supports an `--offline` build mode that downloads direct files (PDFs, zips, images, and optionally YouTube videos via `--include-youtube` + `yt-dlp`) into a clean named folder structure, rewrites HTML links to local relative paths, and prunes undownloaded links and resulting empty pages.

## Architecture
- `content/`: Markdown pages with YAML frontmatter + `nav.yaml` + symbol-explorer area definitions.
- `assets/symbol-explorer/`: 31 PNG symbol grid images.
- `assets/static/`: `favicon.ico`, Google verification files.
- `src/sw_archive/`: Python 3.12+ stdlib-only package:
  - `importer.py`: one-time converter from `work/reference/m_signwriting_org/` to `content/` and `assets/`.
  - `parser.py`: Markdown + frontmatter + structured link-list parser (stdlib only).
  - `builder.py`: online and offline site generator.
  - `offline.py`: asset downloader, cache manager, YouTube hook (`yt-dlp`), link rewriter, and recursive empty-page pruner.
  - `search.py`: search index generator (`search-index.json`).
  - `templates/` or Python HTML emitter + `styles.css` + `site.js` + `symbol-explorer.js` + `search.js`.
- `tests/`: Python `unittest` suite including local HTTP fixture tests for offline mode and headless Chromium checks at 320px and 1200px.
- `.github/workflows/deploy.yml`: test, build, and deploy to GitHub Pages.

## Tickets
- `01-repo-scaffold-and-converter.md`
- `02-static-site-builder-and-styling.md` (blocked by 01)
- `03-symbol-explorer-vanilla-js.md` (blocked by 02)
- `04-client-side-search.md` (blocked by 02)
- `05-offline-asset-downloader-and-rewriter.md` (blocked by 02, 04)
- `06-offline-pruning-and-empty-pages.md` (blocked by 05)
- `07-github-actions-and-contributor-docs.md` (blocked by 03, 04, 06)
