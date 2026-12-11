# 07 GitHub Actions deployment workflow and contributor README

Blocked by: 03, 04, 06
Status: resolved
Type: build

## Goal
Add the GitHub Actions workflow to test, build, and deploy `m.signwriting.org` to GitHub Pages on push to `main`, and write a clear `README.md` for both web contributors (like gleaves) and offline builders.

## Acceptance criteria
- `.github/workflows/deploy.yml` runs on push to `main` and `workflow_dispatch`: runs `python3 -m unittest`, builds the online site (`PYTHONPATH=src python3 -m sw_archive build --out dist`), uploads `dist/` via `actions/upload-pages-artifact`, and deploys via `actions/deploy-pages`.
- `README.md` clearly documents:
  - how to edit or add a page right in the GitHub web UI (`content/*.md` and `content/nav.yaml`),
  - how pushing/merging to `main` publishes automatically to `m.signwriting.org`,
  - how to run a local online build and preview it,
  - how to run an offline build (`--offline`, `--include-youtube`, `--cache-dir`, `--dry-run`) and what `offline-report.json` shows.
- Full test suite (`python3 -m unittest`) and online build pass with exit 0.

## Comments

- Implemented by `gpt-6.2-sol` with `low` reasoning effort, as recorded in the Codex session header.
- The workflow tests and builds the online site on pushes to `main` and on manual runs. Deployments run from `main`. The README covers GitHub editing, Pages setup, local preview, and offline builds.
- Standards review found no issues. Spec review found one issue with Chrome startup on the hosted runner. The browser test helper now passes `--headless`.
- Verification exited 0 for `python3 -m unittest` (31 tests), the online build (243 pages), strict mypy, actionlint, `git diff --check`, and the offline dry run (434 planned assets). A clean checkout passed the tests and build with seven snapshot-dependent skips. The hosted Pages deployment remains unverified.
