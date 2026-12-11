# 03 Symbol explorer with responsive regions and vanilla JS popup

Blocked by: 02
Status: resolved
Type: build

## Goal
Render the 31 symbol explorer pages (`symbol-explorer-groups.html` and `symbol-explorer-group-1.html` through `30`) using the 31 PNGs, responsive clickable regions that scale cleanly without `imageMapResizer.min.js`, and a tiny vanilla JS popup replacing `jsPanel` and jQuery.

## Acceptance criteria
- `symbol-explorer-groups.html` renders the overview PNG with responsive clickable regions (SVG overlay or percentage-positioned links) navigating to each of the 30 group pages.
- Each `symbol-explorer-group-N.html` page renders its PNG with responsive clickable regions that show the symbol name in a clean, dismissible vanilla JS popup/banner when clicked or activated via keyboard (Enter/Space), plus Escape/close button to dismiss.
- Zero jQuery, `imageMapResizer`, or `jsPanel` dependencies.
- Works both on mobile (320px) and desktop (1200px) with accurate hit targets that stay aligned as the image scales.
- Unit + headless Chromium tests verify region counts match the reference HTML for all 31 pages, clicking a group on `symbol-explorer-groups.html` navigates to the group page, and clicking a symbol on `symbol-explorer-group-1.html` displays the expected symbol name at both 320px and 1200px.

## Comments

- Implemented by `gpt-6.2-sol` with `medium` reasoning effort, as recorded in the Codex session header.
- The 31 pages render 682 responsive regions from the imported coordinates. Overview regions link to all 30 groups. Symbol regions open a native name dialog using vanilla JavaScript. Enter and Space open the dialog, and Escape and Close dismiss it and restore focus.
- The Standards review found duplicated Chromium iframe setup, which now uses one helper. The Spec review found partial browser coverage for region counts. The browser and unit tests now compare all 31 pages with the reference snapshot. A separate Chromium input check covered coordinate clicks, Enter, Space, Escape, and focus restoration at 320px and 1200px.
- Final verification exited 0 for the builder tests (7 tests), full unittest suite (15 tests), online build (243 pages), strict mypy, Python compilation, JavaScript syntax checks, the Chromium input check, and `git diff --check`.
