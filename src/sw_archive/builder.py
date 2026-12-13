"""Render the SignWriting archive and its publishing files."""

from collections.abc import Callable
from functools import partial
from html import escape, unescape
from itertools import groupby
import json
from pathlib import Path
import re
from shutil import copyfile
import sys
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree

from . import check_reference_output
from .offline import AssetPlan, OfflineOptions
from .parser import Page, YAMLValue, read_nav, read_page
from .search import SearchEntry, index_page, search_files
from .urls import normalize_href


type LinkDestination = Callable[[str], str | None]
type LocalAsset = Callable[[str], str | None]


DOMAIN = "m.signwriting.org"
INLINE = re.compile(
    r"\\(?P<escaped>.)|(?P<br><br>)|"
    r"\[(?P<label>(?:\\.|[^\]\\])*)\]\((?P<url>[^\s)]*)\)|"
    r"\*(?P<emphasis>(?:\\.|[^*\\])+?)\*"
)
LIST_ITEM = re.compile(r"^(?P<marker>[-*]|\d+\.) (?P<text>.*)$")
HEADING = re.compile(r"^(#{1,6}) (.+)$")
INLINE_FORMATTING = re.compile(r"</?em>|<br>")
ANCHOR_HREF = re.compile(r'(<a [^>]*?href=")([^"]*)"')
ELEMENT_ID = re.compile(r' id="([^"]+)"')


def _destination(url: str) -> str:
    url = normalize_href(url)
    parsed = urlsplit(url)
    if parsed.hostname == DOMAIN and parsed.scheme in {"", "http", "https"}:
        return urlunsplit(("", "", parsed.path.lstrip("/") or "index.html", parsed.query, parsed.fragment))
    return url


def _link(url: str, label_html: str, destination: LinkDestination) -> str:
    href = destination(url)
    return "" if href is None else f'<a href="{escape(href)}">{label_html}</a>'


def _inline(text: str, destination: LinkDestination) -> str:
    parts = []
    end = 0
    for match in INLINE.finditer(text):
        parts.append(escape(text[end:match.start()]))
        if match["escaped"] is not None:
            parts.append(escape(match["escaped"]))
        elif match["br"] is not None:
            parts.append("<br>")
        elif match["url"] is not None:
            parts.append(_link(match["url"], _inline(match["label"], destination), destination))
        else:
            parts.append(f'<em>{_inline(match["emphasis"], destination)}</em>')
        end = match.end()
    parts.append(escape(text[end:]))
    return "".join(parts)


def _body(markdown: str, destination: LinkDestination, *, prune: bool) -> tuple[str, bool]:
    def classify(line: str) -> tuple[str, str]:
        if heading := HEADING.fullmatch(line):
            return f"h{len(heading[1])}", heading[2]
        if item := LIST_ITEM.fullmatch(line):
            marker = item["marker"]
            kind = {"-": "button-list", "*": "ul"}.get(marker, "ol")
            return kind, item["text"]
        if line == "---":
            return "hr", ""
        return ("p", line) if line.strip() else ("", "")

    blocks = []
    has_prose = False
    has_link_list = False

    def list_destination(url: str) -> str | None:
        nonlocal has_link_list
        has_link_list = True
        return destination(url)

    def visible(html: str) -> bool:
        return not prune or bool(INLINE_FORMATTING.sub("", html).strip())

    for kind, lines in groupby(map(classify, markdown.splitlines()), key=lambda line: line[0]):
        if kind == "p":
            text = "\n".join(line for _, line in lines)
            paragraph = _inline(text, destination)
            if visible(paragraph):
                blocks.append(f"<p>{paragraph}</p>")
                has_prose = True
        elif kind == "hr":
            blocks.extend("<hr>" for _ in lines)
        elif kind in {"ul", "ol", "button-list"}:
            tag = "ul" if kind == "button-list" else kind
            attributes = ' class="button-list"' if kind == "button-list" else ""
            rendered = (_inline(line, list_destination) for _, line in lines)
            items = "\n".join(f"<li>{item}</li>" for item in rendered if visible(item))
            if items or not prune:
                blocks.append(f"<{tag}{attributes}>\n{items}\n</{tag}>")
                has_prose = True
        elif kind:
            for _, line in lines:
                heading = _inline(line, destination)
                if visible(heading):
                    blocks.append(f"<{kind}>{heading}</{kind}>")
    html = "\n".join(blocks)
    # A link list with no usable links is empty even if it has an introduction.
    return html, "<a href=" in html or (has_prose and not has_link_list)


def _record(value: YAMLValue) -> dict[str, YAMLValue]:
    if not isinstance(value, dict):
        raise ValueError("Expected a YAML mapping")
    return value


def _items(value: YAMLValue) -> list[YAMLValue]:
    if not isinstance(value, list):
        raise ValueError("Expected a YAML list")
    return value


def _labeled_link(value: YAMLValue, destination: LinkDestination) -> str:
    link = _record(value)
    return _link(str(link["href"]), escape(str(link["label"])), destination)


def _navigation(nav: dict[str, YAMLValue], destination: LinkDestination, *, prune: bool = False) -> str:
    sections = []
    for item in _items(nav["sections"]):
        section = _record(item)
        label = escape(str(section["label"]))
        rendered = (_labeled_link(link, destination) for link in _items(section["links"]))
        links = "\n".join(f"<li>{link}</li>" for link in rendered if link)
        if prune and not links:
            continue
        sections.append(
            f'<li><details name="sections"><summary>{label}</summary>\n'
            f'<ul class="nav-links">\n{links}\n</ul></details></li>'
        )
    menus = "\n".join(sections)
    return f"""<header class="site-header">
<nav class="site-nav" aria-label="Main navigation">
  {_labeled_link(nav["brand"], destination)}
  <a href="all-pages.html">All pages</a>
  <ul class="nav-sections">
    {menus}
  </ul>
  <div class="site-search" role="search" hidden>
    <input type="search" aria-label="Search the archive" placeholder="Search the archive"
           aria-controls="search-results" autocomplete="off">
    <span class="search-status" role="status"></span>
    <ul class="search-results" id="search-results" aria-label="Search results" hidden></ul>
  </div>
</nav>
</header>"""


def _symbol_region(
    region: dict[str, YAMLValue], width: int, height: int,
    destination: LinkDestination,
) -> str:
    coords = _items(region["coords"])
    if region["shape"] != "rect" or len(coords) != 4:
        raise ValueError("Expected four coordinates for a rectangular symbol region")
    left, top, right, bottom = (int(str(value)) for value in coords)
    style = (
        f"left:{left / width:.8%};top:{top / height:.8%};"
        f"width:{(right - left) / width:.8%};height:{(bottom - top) / height:.8%}"
    )
    label = escape(str(region["label"]))
    attributes = f'class="symbol-region" style="{style}" aria-label="{label}"'
    if "href" in region:
        url = destination(str(region["href"]))
        return "" if url is None else f'<a {attributes} href="{escape(url)}"></a>'
    return f'<button {attributes} type="button" aria-haspopup="dialog"></button>'


def _symbol_explorer(explorer: dict[str, YAMLValue], title: str, destination: LinkDestination) -> str:
    image = escape(str(explorer["image"]))
    alt = escape(str(explorer.get("alt", title)))
    width, height = int(str(explorer["width"])), int(str(explorer["height"]))
    if width <= 0 or height <= 0:
        raise ValueError("Expected positive symbol grid dimensions")
    regions = [_record(area) for area in _items(explorer["areas"])]
    controls = "\n".join(_symbol_region(region, width, height, destination) for region in regions)
    grid = f"""<div class="symbol-grid">
  <img src="{image}" width="{width}" height="{height}" alt="{alt}">
  {controls}
</div>"""
    if any("href" not in region for region in regions):
        grid += """
<dialog class="symbol-popup" aria-labelledby="symbol-name">
  <p id="symbol-name"></p>
  <form method="dialog"><button type="submit" autofocus>Close</button></form>
</dialog>
<script src="assets/symbol-explorer.js" defer></script>"""
    return grid


def _page_content(
    page: Page, destination: LinkDestination, local_asset: LocalAsset | None = None, *, prune: bool = False,
) -> str | None:
    content, has_content = _body(page.markdown, destination, prune=prune)
    if not re.search(r"^# ", page.markdown, re.MULTILINE):
        content = f"<h1>{escape(page.title)}</h1>\n{content}"
    if "youtube_embed" in page.metadata:
        embed = str(page.metadata["youtube_embed"])
        url = local_asset(embed) if local_asset is not None else None
        if url is not None:
            has_content = True
            content += f'\n<video class="video" src="{escape(url)}" controls aria-label="SignWriting video"></video>'
        elif not prune:
            content += f'\n<iframe class="video" src="{escape(embed)}" title="SignWriting video" allowfullscreen></iframe>'
    if "symbol_explorer" in page.metadata:
        has_content = True
        content += "\n" + _symbol_explorer(_record(page.metadata["symbol_explorer"]), page.title, destination)
    if prune and not has_content and page.slug != "index":
        return None
    return content


def _all_pages(entries: list[SearchEntry]) -> str:
    sections: dict[str, list[str]] = {}
    for entry in sorted(entries, key=lambda entry: entry["title"].casefold()):
        section = entry["section"]
        sections.setdefault(section, []).append(
            f'<li><a href="{escape(entry["url"])}">{escape(entry["title"])}</a> '
            f'— {escape(entry["description"])}</li>'
        )
    parts = ["<h1>All pages</h1>", "<p>Use Find in page (Ctrl+F or ⌘F) to search titles and descriptions.</p>"]
    for section, items in sorted(sections.items()):
        heading = section.replace("-", " ").title()
        parts.extend([f"<h2>{escape(heading)}</h2>", '<ul class="page-list">', *items, "</ul>"])
    return "\n".join(parts)


def _render(title: str, description: str, navigation: str, content: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{escape(description)}">
  <title>{escape(title)}</title>
  <link rel="icon" href="favicon.ico">
  <link rel="stylesheet" href="assets/site.css">
  <script src="search-index.js" defer></script>
  <script src="assets/search.js" defer></script>
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
{navigation}
<main id="main">
<article>
{content}
</article>
</main>
</body>
</html>
"""


def _record_links(collect: Callable[[str], None], url: str) -> str:
    collect(url)
    return url


def _asset_copies(root: Path) -> dict[str, Path]:
    assets = root / "assets"
    copies = {source.name: source for source in (assets / "static").iterdir() if source.is_file()}
    shared_assets = ("site.css", "symbol-explorer.js", "search.js")
    for source in [*(assets / name for name in shared_assets), *assets.glob("symbol-explorer/*.png")]:
        copies[source.relative_to(root).as_posix()] = source
    return copies


def _local_destination(url: str, pages: set[str], assets: dict[str, Path]) -> str | None:
    href = urlsplit(_destination(url))
    if href.scheme or href.netloc:
        return None
    if not href.path:
        return urlunsplit(href)
    path = urlsplit(urljoin("file:///", href.path)).path.lstrip("/") or "index.html"
    name = unquote(path)
    if name != "all-pages.html" and name not in pages and name not in assets:
        return None
    return urlunsplit(("", "", path, href.query, href.fragment))


def _previous_pages(sitemap: Path) -> set[str]:
    try:
        locations = ElementTree.parse(sitemap).findall("./{*}url/{*}loc")
    except (FileNotFoundError, ElementTree.ParseError):
        return set()
    pages = set()
    for location in locations:
        url = location.text or ""
        name = url.removeprefix(f"https://{DOMAIN}/")
        if url != name and re.fullmatch(r"[^/\\?#]+\.html", name):
            pages.add(name)
    return pages


def _fix_page_fragments(documents: dict[str, str]) -> dict[str, str]:
    # The renderer escapes attribute values and emits IDs and hrefs in double quotes.
    page_ids = {name: set(ELEMENT_ID.findall(document)) for name, document in documents.items()}

    def fix_links(name: str, document: str) -> str:
        def replace(match: re.Match[str]) -> str:
            href = urlsplit(unescape(match[2]))
            target = unquote(href.path) or name
            if href.fragment and target in page_ids and unquote(href.fragment) not in page_ids[target]:
                path = href.path or name
                return match[1] + escape(urlunsplit(href._replace(path=path, fragment=""))) + '"'
            return match[0]

        return ANCHOR_HREF.sub(replace, document)

    return {name: fix_links(name, document) for name, document in documents.items()}


def build_site(root: Path, output: Path, *, offline: OfflineOptions | None = None) -> int:
    """Build all content pages and copy their assets to the output directory."""
    content = root / "content"
    pages = [read_page(path) for path in sorted(content.glob("*.md"))]
    if not pages:
        raise ValueError(f"No Markdown pages found in {content}")
    copies = _asset_copies(root)
    page_names = {f"{page.slug}.html" for page in pages}
    if "all-pages.html" in page_names:
        raise ValueError("The all-pages slug is reserved for the generated index")
    surviving = page_names.copy()
    plan: AssetPlan | None = None
    try:
        nav = read_nav(content / "nav.yaml")
        destination: LinkDestination = _destination
        local_asset: LocalAsset | None = None
        if offline is not None:
            plan = AssetPlan(offline.include_youtube)

            def collect_external(plan: AssetPlan, url: str, section: str, slug: str) -> None:
                if _local_destination(url, page_names, copies) is None:
                    plan.collect(url, section, slug)

            for page in pages:
                collect = partial(collect_external, plan, section=str(page.metadata.get("section", "archive")),
                                  slug=page.slug)
                _page_content(page, partial(_record_links, collect), collect)
            collect_nav = partial(collect_external, plan, section="index", slug="index")
            _navigation(nav, partial(_record_links, collect_nav))
            if offline.dry_run:
                plan.describe()
                return len(pages)
            check_reference_output(root, output)
            for warning in plan.download(root, output, offline):
                print(f"Warning: {warning}", file=sys.stderr)

            def offline_destination(url: str, plan: AssetPlan = plan) -> str | None:
                if local := plan.local_path(url):
                    return local
                return _local_destination(url, surviving, copies)

            destination = offline_destination
            local_asset = plan.local_path

        while True:
            articles = {}
            for page in pages:
                name = f"{page.slug}.html"
                if name in surviving:
                    article = _page_content(page, destination, local_asset, prune=offline is not None)
                    if article is not None:
                        articles[name] = (page, article)
            if articles.keys() == surviving:
                break
            surviving = set(articles)

        navigation = _navigation(nav, destination, prune=offline is not None)
        documents = {
            name: _render(page.title, page.description, navigation, article)
            for name, (page, article) in articles.items()
        }
        entries = [index_page(page, name, article) for name, (page, article) in articles.items()]
    except KeyError as error:
        raise ValueError(f"Missing YAML field: {error}") from error

    documents["all-pages.html"] = _render(
        "All pages", "Browse the SignWriting archive by section.", navigation, _all_pages(entries)
    )
    indexes = search_files(entries)
    previously_built = set()
    if offline is not None:
        documents = _fix_page_fragments(documents)
        previously_built = _previous_pages(output / "sitemap.xml")
    published_pages = tuple(documents)
    report = None if plan is None else plan.counts | {"pruned_pages": len(page_names - surviving)}
    if report is not None:
        documents["offline-report.json"] = json.dumps(report, indent=2) + "\n"
    stale_pages = [output / name for name in sorted((page_names | previously_built) - documents.keys() - copies.keys())]
    targets = [output / name for name in (*copies, *documents, *indexes, "sitemap.xml", "CNAME")]
    for target in (output, *targets, *stale_pages):
        check_reference_output(root, target)
    for directory in {target.parent for target in targets}:
        directory.mkdir(parents=True, exist_ok=True)
    for path, source in copies.items():
        copyfile(source, output / path)
    for name, document in (documents | indexes).items():
        (output / name).write_text(document, encoding="utf-8")

    sitemap = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for name in published_pages:
        ElementTree.SubElement(ElementTree.SubElement(sitemap, "url"), "loc").text = f"https://{DOMAIN}/{name}"
    ElementTree.ElementTree(sitemap).write(output / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    (output / "CNAME").write_text(f"{DOMAIN}\n", encoding="utf-8")
    for stale_page in stale_pages:
        stale_page.unlink(missing_ok=True)
    if report is not None:
        print(
            f'Offline build: {report["downloaded"]} downloaded, {report["cached"]} cached, '
            f'{report["failed"]} failed, {report["skipped_external"]} skipped external, '
            f'{report["pruned_pages"]} pruned page(s).'
        )
    return len(articles)
