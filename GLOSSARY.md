# Glossary

- **archive**: This repository (`sutton-signwriting/archive`), the source and static site generator for `m.signwriting.org`.
- **page**: One HTML output file (for example `library-textbooks-basics.html`) generated from one Markdown source file in `content/`.
- **frontmatter**: The YAML block at the top of a content Markdown file holding `title`, `description`, `section`, `slug`, and optional page metadata.
- **section**: One of the six top-level navigation groups (`software`, `library`, `learning`, `community`, `news`, `about`), plus `symbol-explorer` and root pages (`index`).
- **nav**: The shared top navigation bar defined once in `content/nav.yaml` and rendered on every page.
- **symbol explorer**: The 31 interactive pages (`symbol-explorer-groups.html` and `symbol-explorer-group-1.html` through `30`) that display PNG symbol grids with clickable regions and a vanilla JS name popup.
- **online build**: The default build (`sw_archive build`) that emits `dist/` for GitHub Pages (`m.signwriting.org`), keeping external links pointing to their remote URLs.
- **offline build**: A build (`sw_archive build --offline`) that downloads direct external files into `dist/files/`, rewrites links to local relative paths, and prunes undownloaded links and empty pages so the site works standalone without internet access.
- **direct file**: A downloadable external asset linked from a page (such as `.pdf`, `.zip`, `.jpg`, `.png`), as opposed to a general external webpage.
- **link pruning**: Removing external links whose targets were not downloaded during an offline build, along with any page that becomes empty of links/content as a result.
- **search index**: The build-time JSON index (`search-index.json`) powering offline-capable client-side search across all built pages.
- **reference snapshot**: The untracked, read-only copy of the legacy PHP site at `work/reference/m_signwriting_org/`.
