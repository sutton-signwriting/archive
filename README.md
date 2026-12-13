# SignWriting archive

This repository contains the pages and static site builder for [m.signwriting.org](https://m.signwriting.org/).

## Edit pages on GitHub

1. Open [content/](content/) in GitHub. To edit a page, open its Markdown file and select the pencil icon. For example, `library-textbooks-basics.html` comes from `content/library-textbooks-basics.md`.
2. To add a page, select **Add file → Create new file** in `content/`. Copy the frontmatter (the fields between the two `---` lines) from a similar page. Pick a unique slug, use it for both the `slug` field and the Markdown filename, and fill in the `title`, `description`, and `section` fields. Write the page body in Markdown. Keep existing filenames and slugs when editing so published URLs still work.
3. Link to a new page from a related Markdown page using a relative target such as `new-page.html`. If it belongs in the shared navigation, edit [content/nav.yaml](content/nav.yaml) and add a `label` and `href` under the appropriate section's `links`, following the existing indentation.
4. Select **Commit changes…**. Choose a new branch and open a pull request against `main` so a maintainer can review the changes together. GitHub may prompt you to fork the repository if you lack write access.

## Navigate and find pages

Open a section in the header to see its links. The menus use native HTML `<details>` and `<summary>` and work without JavaScript on desktop and mobile, over HTTP or directly from `file://`.

Choose **All pages** in the header and use Ctrl+F (Command+F on Mac) to find a title or description. The builder generates `all-pages.html` from the content pages, grouped by section and sorted by title. Offline copies list only pages that survive pruning. The slug `all-pages` is reserved for this index.

With JavaScript enabled, the header also offers search across titles, descriptions, headings, and link labels. It loads the local `search-index.js` and `assets/search.js` files, so search works offline. The search box stays hidden without JavaScript.

## Publishing

Each push to `main`, including a merged pull request, runs the tests, builds the online site, and deploys it automatically to `m.signwriting.org` after the tests and build pass. In the repository's **Actions** tab, open **Deploy archive to GitHub Pages** to check progress or run it manually from `main`.

For initial setup, a maintainer selects **GitHub Actions** as the source under **Settings → Pages**, configures `m.signwriting.org` as the custom domain, and points its DNS CNAME record at `sutton-signwriting.github.io`. See [GitHub's custom domain setup guide](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site).

## Build and preview locally

Clone the repository or download and extract its source ZIP. Run these commands from the repository root with Python 3.12 or newer. The builder uses only the Python standard library.

```sh
PYTHONPATH=src python3 -m sw_archive build --out dist
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open <http://127.0.0.1:8000/>. The online build keeps external links pointing at their original destinations.

Run the test suite with `python3 -m unittest`. Browser tests use Chromium or a Chrome executable selected with `CHROMIUM_PATH`. The JavaScript unit test uses Node.js. The suite skips the corresponding checks when these tools or the local legacy reference snapshot are unavailable.

## Build an offline copy

```sh
PYTHONPATH=src python3 -m sw_archive build --offline --out dist-offline
```

The offline build needs internet access to fetch linked direct files such as PDFs, ZIPs, and images. It stores them under `dist-offline/files/`, rewrites their links to relative paths, and removes unavailable external links and pages made empty by that removal. Open `dist-offline/index.html` in a browser. Keep the full output folder together if you move or share it.

- `--include-youtube` downloads linked YouTube videos when `yt-dlp` is available on your PATH. By default, the offline build skips those videos.
- `--cache-dir PATH` selects the cache reused across builds. The default is `.cache/offline`.
- `--dry-run` with `--offline` prints the download plan without making requests or writing files.

After an offline build, `dist-offline/offline-report.json` records counts of new downloads (`downloaded`), cache hits (`cached`), failed downloads (`failed`), skipped external destinations (`skipped_external`), and removed pages (`pruned_pages`). The build prints the same summary in the terminal.
