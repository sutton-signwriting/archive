# 0004 Offline build mode with local asset download and pruning

Status: Accepted
Date: 2026-12-11

## Context
Users want to download the GitHub source and build a self-contained local copy of the site that includes local copies of PDFs and other linked files, organized cleanly by name, with HTML links updated to local paths and undownloaded items removed.

## Decision
- Provide `python3 -m sw_archive build --offline` (with options such as `--cache-dir`, `--include-youtube`, `--dry-run`, `--only-section`, `--limit`).
- Download direct files (`.pdf`, `.zip`, `.jpg`, `.png`, etc.) into a deterministic, human-readable folder tree under `dist/files/<section>/<page-slug>/<filename>`.
- When `--include-youtube` is passed, invoke `yt-dlp` if installed on PATH to fetch linked YouTube videos into `dist/files/videos/` and rewrite those links to local video files; if `yt-dlp` is not installed, warn clearly and treat YouTube links as undownloaded.
- Rewrite HTML links for downloaded assets to relative local paths (`files/...`).
- Remove any external link whose target was not downloaded (external web pages, skipped YouTube links, or failed downloads).
- Recursively prune any page that becomes empty of content/links after link removal, removing links to pruned pages from parent pages, the nav bar, `sitemap.xml`, and `search-index.json`. Keep `index.html` as the entry point for offline navigation and search when its video is unavailable.
- Emit a structured `offline-report.json` and CLI summary showing downloaded, cached, failed, skipped, and pruned counts.

## Consequences
- The offline output is a clean, self-contained folder with no dead external links or empty stub pages.
- Re-running `--offline` reuses the local cache directory instead of re-downloading hundreds of PDFs.
