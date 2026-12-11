# 06 Offline build mode: prune undownloaded links and empty pages

Blocked by: 05
Status: resolved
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

- Implemented by `gpt-6.2-sol` with `medium` reasoning effort, as recorded in the Codex session header.
- Offline builds remove unavailable destinations, prune empty link lists and hubs to a fixed point, and regenerate navigation, the sitemap, and both search indexes. The homepage remains the entry point for navigation and search when its video is unavailable. `offline-report.json` and the CLI summarize downloaded, cached, failed, skipped external, and pruned page counts.
- The Standards review found two behavior issues and one duplication suggestion. The Spec review found four issues. The follow-up accounts for empty formatting and links in headings, documents the homepage decision, shares video discovery with rendering, prunes link lists with only introductory prose, removes stale generated pages, and repairs missing fragments.
- Final verification exited 0 for the focused pruning tests (5), full unittest suite (31, including Chromium), strict mypy, Python compilation, `git diff --check`, the online build (243 pages), the request-free offline dry run (434 planned assets), and the whole-archive loopback audit (148 surviving pages, 95 pruned). Offline tests used loopback HTTP and mocked `yt-dlp`.
