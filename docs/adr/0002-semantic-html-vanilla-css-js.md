# 0002 Plain semantic HTML with small modern CSS and vanilla JS

Status: Accepted
Date: 2026-12-11

## Context
The legacy site mixes Bootstrap 4.4.1 (207 pages), jQuery 3.4.1, Popper, Bootstrap 5.0.2 (36 pages), `imageMapResizer.min.js`, and `jsPanel`. It also contains unclosed HTML tags.

## Decision
- Drop Bootstrap, jQuery, Popper, `imageMapResizer`, and `jsPanel`.
- Render clean, valid semantic HTML5 (`<header>`, `<nav>`, `<main>`, `<article>`) with a single small modern CSS stylesheet preserving the mobile-first stacked button-list feel.
- Use native `<details>` and `<summary>` for each navigation section. CSS arranges the sections as desktop dropdowns or stacked mobile menus. Navigation requires no JavaScript.
- Link to a static `all-pages.html` in every header. Generate it after offline pruning so browser Find (Ctrl+F) can search titles and descriptions by section across the available pages.
- Use small, dependency-free scripts for the keyboard-accessible symbol explorer popup and optional client-side search. Load the search index as a local script so it works over `file://`. Keep the search box hidden until search initializes.

## Consequences
- Pages load fast, work cleanly offline over `file://` or local HTTP, and have zero third-party JS/CSS dependencies.
- Both desktop (1200px) and mobile (320px) layouts are tested in headless Chromium.
