# 0002 Plain semantic HTML with small modern CSS and vanilla JS

Status: Accepted
Date: 2026-12-11

## Context
The legacy site mixes Bootstrap 4.4.1 (207 pages), jQuery 3.4.1, Popper, Bootstrap 5.0.2 (36 pages), `imageMapResizer.min.js`, and `jsPanel`. It also contains unclosed HTML tags.

## Decision
- Drop Bootstrap, jQuery, Popper, `imageMapResizer`, and `jsPanel`.
- Render clean, valid semantic HTML5 (`<header>`, `<nav>`, `<main>`, `<article>`) with a single small modern CSS stylesheet preserving the mobile-first stacked button-list feel.
- Use tiny, zero-dependency vanilla JavaScript for:
  - responsive navigation dropdowns / mobile menu toggle,
  - the symbol explorer tap-for-name popup (with keyboard accessibility),
  - offline-capable client-side search.

## Consequences
- Pages load fast, work cleanly offline over `file://` or local HTTP, and have zero third-party JS/CSS dependencies.
- Both desktop (1200px) and mobile (320px) layouts are tested in headless Chromium.
