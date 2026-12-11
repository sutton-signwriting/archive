# 05 Offline build mode: asset downloader, cache, and link rewriter

Blocked by: 02, 04
Status: resolved
Type: build

## Goal
Implement `python3 -m sw_archive build --offline` to download direct linked files (`.pdf`, `.zip`, `.jpg`, `.png`, etc.) into a clean, named local folder structure, cache downloads across runs, optionally download YouTube videos via `yt-dlp` when `--include-youtube` is passed, and rewrite HTML links to local relative paths.

## Acceptance criteria
- CLI supports `--offline`, `--cache-dir <path>` (default `.cache/offline`), `--include-youtube`, `--dry-run`, `--timeout <sec>`, and `--max-workers <n>`.
- Direct files (`.pdf`, `.zip`, `.jpg`, `.jpeg`, `.png`, `.gif`, `.svg`, `.mp4`, `.mp3`, `.doc`, `.docx`, `.epub`) are downloaded into a deterministic, readable layout under `dist/files/<section>/<page-slug>/<clean-filename>` (deduplicating or sharing cleanly if the same URL is linked from multiple pages).
- Re-running `--offline` reuses already-cached files in `--cache-dir` without re-fetching them.
- When `--include-youtube` is set, invokes `yt-dlp` (if available on PATH) to download linked YouTube videos into `dist/files/videos/` and rewrites those links (and the `index.html` embed if downloaded) to local relative paths; if `yt-dlp` is not installed, logs a clear warning and continues gracefully.
- HTML links to downloaded assets are rewritten to relative paths (`files/...`) so the output folder works when moved anywhere or opened via `file://`.
- Unit tests (`tests/test_offline.py`) spin up a local `http.server` fixture serving mock PDFs, zips, and 404s (no live internet required), verifying download, naming, caching, `--dry-run`, link rewriting, and mocked `yt-dlp` integration.

## Comments

- Implemented by `gpt-6.2-sol` with `medium` reasoning effort, as recorded in the Codex session header.
- The offline build downloads direct files to `files/<section>/<page-slug>/`, shares repeated URLs, and reuses cached files. `--include-youtube` downloads shared videos to `files/videos/` and replaces the home-page embed with a local video player when available. `--dry-run` lists planned assets without writing files or making requests. Ticket 06 covers pruning and the offline report.
- The Standards review led to a shared URL lookup, explicit local video resolution, checks on the actual staging directories, and skipping YouTube links when `yt-dlp` is missing. The Spec review led to same-host file discovery, preserved YouTube start times, and restoration of the existing online output rules. All ticket 05 findings were addressed.
- Verification exited 0 for the focused offline tests (8 tests), full unittest suite (26 tests), strict mypy, Python compilation, `git diff --check`, online build (243 pages), and a full-content offline dry run (520 planned assets). Offline tests used loopback HTTP fixtures and mocked `yt-dlp`.
