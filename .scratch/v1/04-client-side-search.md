# 04 Offline-friendly client-side search

Blocked by: 02
Status: ready-for-agent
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
