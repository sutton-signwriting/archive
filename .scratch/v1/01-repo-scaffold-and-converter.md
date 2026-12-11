# 01 Repo scaffold and reference HTML-to-Markdown converter

Blocked by: none
Status: resolved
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

- Implemented by `gpt-6.2-sol` with `medium` reasoning effort, as recorded in the Codex session header.
- Import with `PYTHONPATH=src python3 -m sw_archive import`. A fresh import reproduced all 243 pages, six navigation menus, 31 symbol-explorer PNGs and their clickable regions, and three static files. Link parity covered 897 page destinations and 40 brand and navigation destinations. Two reference pages without a description have an empty `description` field.
- Verification passed with exit code 0 for `python3 -m unittest discover -v` (8 tests), strict mypy, `python3 -m compileall -q src tests`, the fresh-import comparison, and the YAML and Markdown rendering audit. The six snapshot-based tests skip when the reference directory is unavailable.
- Code review found two standards suggestions and two gaps in the spec tests. The follow-up commit names the Markdown block fields, shares destination setup, checks encoded URLs without decoding reserved characters, and validates YAML indentation.
