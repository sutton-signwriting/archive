# 0003 Python 3 stdlib static builder with URL parity

Status: Accepted
Date: 2026-12-11

## Context
Both GitHub Actions CI and anyone downloading the repo to run an offline build need a simple, zero-friction build tool. Existing inbound links and bookmarks point to exact `.html` paths on `m.signwriting.org`.

## Decision
- Implement the generator and offline builder as a Python 3.12+ package (`src/sw_archive/`) using only the Python standard library (zero required third-party pip packages for building).
- Preserve exact `.html` output filenames for all 243 content pages.
- Drop `.htaccess`.
- Auto-generate `sitemap.xml` and `CNAME` (`m.signwriting.org`) at build time.
- Upgrade `http://www.signwriting.org/...` links to `https://www.signwriting.org/...` during conversion/build.

## Consequences
- Anyone with Python 3 can clone the repo and build online or offline without installing Node, Ruby, or Hugo.
- Existing URLs on `m.signwriting.org` do not break when cut over to GitHub Pages.
