# 06 Offline build mode: prune undownloaded links and empty pages

Blocked by: 05
Status: ready-for-agent
Type: build

## Goal
Complete `--offline` mode so any external link whose target was not downloaded is removed from the built HTML, and any page that becomes empty of links/content as a result is pruned cleanly from parent pages, the navbar, `sitemap.xml`, and the search index.

## Acceptance criteria
- In `--offline` mode, every external link not backed by a downloaded local file (such as external websites like Amazon/Wikipedia/DOIs, YouTube links when `--include-youtube` is off, or failed 404/timeout downloads) is removed from the rendered page.
- If removing undownloaded links leaves a leaf link-list page with no remaining links (or a hub page whose child pages were all pruned), that page is pruned from `dist/`.
- Pruning runs to a fixed point: links pointing to pruned pages are removed from parent pages, `nav.yaml` dropdowns (and empty dropdown menus are hidden), `sitemap.xml`, and `search-index.json` / `search-index.js`.
- Informational prose pages that have no external links (like FAQ answers or overview text) and symbol-explorer pages (whose PNGs are already local) are kept.
- Emits `dist/offline-report.json` and a clear CLI summary listing downloaded, cached, failed, skipped-external, and pruned-page counts.
- Unit tests (`tests/test_offline_pruning.py`) verify link removal, cascading empty-page pruning, nav/sitemap/search-index cleanup, zero broken internal or remaining external links in the offline `dist/`, and preservation of local prose/symbol-explorer pages.

## Comments
