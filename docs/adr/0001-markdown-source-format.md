# 0001 Markdown source format with YAML frontmatter

Status: Accepted
Date: 2026-12-11

## Context
The legacy `m.signwriting.org` site consists of 243 hand-edited HTML pages with PHP includes for `navbar.html` and `showname.html`. Moving to GitHub should make it easy for gleaves and other contributors to edit pages directly in the GitHub web UI without touching layout boilerplate or HTML tags.

## Decision
- Store each content page as a Markdown file with a YAML frontmatter block under `content/` (for example `content/library-textbooks-basics.md`), where the filename stem matches the output `.html` filename.
- Store shared navigation once in `content/nav.yaml`.
- Store symbol explorer grid metadata (image path, dimensions, clickable areas) in structured frontmatter or YAML beside the 31 PNGs in `assets/symbol-explorer/`.
- Keep the two Google verification files and `favicon.ico` in `assets/static/` so the build copies them verbatim to the output root.

## Consequences
- Contributors edit plain text Markdown and YAML lists instead of duplicated Bootstrap HTML.
- Link buttons, headings, and structured lists can be parsed reliably by both the online builder and the offline link-pruning builder.
- One-time conversion from `work/reference/m_signwriting_org/` must verify 100% page and link parity.
