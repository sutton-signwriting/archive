# 0005 GitHub Pages deployment via GitHub Actions

Status: Accepted
Date: 2026-12-11

## Context
The site is moving off the legacy server (`gleaves` user / nexus) to GitHub so `m.signwriting.org` can be hosted directly from `sutton-signwriting/archive` and maintained collaboratively via GitHub.

## Decision
- Add `.github/workflows/deploy.yml` triggered on pushes to `main` (and `workflow_dispatch`).
- CI runs the unit test suite, builds the online site into `dist/` (including `CNAME` with `m.signwriting.org`), and deploys `dist/` using official GitHub Pages actions (`actions/upload-pages-artifact` and `actions/deploy-pages`).

## Consequences
- Pushing or merging an edit on `main` automatically publishes to `m.signwriting.org`.
- `gleaves` can be granted GitHub repo access and edit pages directly without needing server SSH access.
