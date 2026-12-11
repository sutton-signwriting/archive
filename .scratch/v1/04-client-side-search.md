# 04 Offline-friendly client-side search

Blocked by: 02
Status: resolved
Type: build

## Goal
Replace the legacy Google `sitesearch` form in the navbar with a fast, zero-dependency client-side search that works both online on GitHub Pages and offline on local builds.

## Acceptance criteria
- Build step generates `dist/search-index.json` (and/or a tiny `search-index.js` fallback so it even works over `file://` without CORS issues) indexing page title, description, section, headings, and link labels for all built pages.
- Navbar includes a search input that filters and displays matching pages (with title, section, and snippet/link) in an accessible dropdown or dedicated `search.html` view, with no external network requests.
- Works over both HTTP and `file://` protocol.
- Unit tests verify the generated index covers all 243 pages and matches known queries (for example "SignWriting Basics", "FAQ", "Index on Circle").
- Headless Chromium test verifies typing a query in the navbar search returns clickable results at 320px and 1200px.

## Comments

- Implemented by `gpt-6.2-sol` with `medium` reasoning effort, as recorded in the Codex session header.
- The build emits `search-index.json` and `search-index.js` for all 243 content pages. The navbar searches the local script index over HTTP and `file://`, with linked results, sections, and excerpts. Search needs no external service.
- The Standards review found two maintainability issues. Search now pairs display text with its normalized form, and the navigation and search dropdowns share their visual styles. The Spec review found that the symbol dialog's Close button was indexed and that query matching lacked a unit test. The fix keeps named symbol regions searchable, excludes the dialog control, and tests the production matcher against the generated index.
- Final verification exited 0 for the builder tests (10 tests), full unittest suite (18 tests), default build (243 pages), strict mypy, Python compilation, JavaScript syntax checks, and `git diff --check`. Chromium verified search and result navigation at 320px and 1200px over HTTP and `file://`. The direct query unit test uses Node.js when available.
