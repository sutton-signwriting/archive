# 01 Repo scaffold and reference HTML-to-Markdown converter

Blocked by: none
Status: ready-for-agent
Type: build

## Goal
Scaffold the `src/sw_archive/` Python 3 stdlib package and convert all 243 legacy HTML pages from `work/reference/m_signwriting_org/` into clean, contributor-friendly Markdown files with YAML frontmatter under `content/`, plus `content/nav.yaml`, symbol-explorer definitions, and static assets.

## Acceptance criteria
- `src/sw_archive/` package created with `__init__.py`, `__main__.py`, and `importer.py` (Python 3.12+ stdlib only, no third-party dependencies).
- Running the importer against `work/reference/m_signwriting_org/` populates:
  - `content/<slug>.md` for all 243 content pages (every `.html` except `navbar.html`, `showname.html`, and the two `google*.html` verification files), preserving title, meta description, heading, prose paragraphs, subheadings, button/link lists, and any YouTube embed on `index.html`.
  - `content/nav.yaml` capturing the 6 top-level dropdown menus and all their links cleanly (fixing the unclosed `<div>` tags from the legacy navbar).
  - `assets/symbol-explorer/` containing the 31 PNGs, with each symbol-explorer `.md` file carrying its image path, dimensions, and clickable `<area>` entries in frontmatter.
  - `assets/static/` containing `favicon.ico` and the two `google*.html` verification files.
- `http://www.signwriting.org/...` links are upgraded to `https://www.signwriting.org/...` during import.
- Unclosed tags like `<cite>` in legacy pages are cleaned up.
- `.htaccess` is not imported.
- Unit tests in `tests/test_importer.py` verify 100% page count parity (243 pages), zero lost internal or external links compared to `work/reference/m_signwriting_org/` (accounting for the `http` -> `https` upgrade on `www.signwriting.org`), and valid frontmatter on every generated `.md` file.
- `work/reference/m_signwriting_org/` remains untouched and untracked.

## Comments
