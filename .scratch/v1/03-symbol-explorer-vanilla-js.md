# 03 Symbol explorer with responsive regions and vanilla JS popup

Blocked by: 02
Status: ready-for-agent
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
