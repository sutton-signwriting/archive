"""Render the SignWriting archive and its publishing files."""

from collections.abc import Callable
from functools import partial
from html import escape
from itertools import groupby
from pathlib import Path
import re
from shutil import copyfile
import sys
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree

from . import check_reference_output
from .offline import AssetPlan, OfflineOptions
from .parser import Page, YAMLValue, read_nav, read_page
from .search import index_page, search_files
from .urls import normalize_href


type LinkDestination = Callable[[str], str]
type LocalAsset = Callable[[str], str | None]


DOMAIN = "m.signwriting.org"
INLINE = re.compile(
    r"\\(?P<escaped>.)|(?P<br><br>)|"
    r"\[(?P<label>(?:\\.|[^\]\\])*)\]\((?P<url>[^\s)]*)\)|"
    r"\*(?P<emphasis>(?:\\.|[^*\\])+?)\*"
)
LIST_ITEM = re.compile(r"^(?P<marker>[-*]|\d+\.) (?P<text>.*)$")
HEADING = re.compile(r"^(#{1,6}) (.+)$")


def _destination(url: str) -> str:
    url = normalize_href(url)
    parsed = urlsplit(url)
    if parsed.hostname == DOMAIN and parsed.scheme in {"", "http", "https"}:
        return urlunsplit(("", "", parsed.path.lstrip("/") or "index.html", parsed.query, parsed.fragment))
    return url


def _link(url: str, label_html: str, destination: LinkDestination) -> str:
    return f'<a href="{escape(destination(url))}">{label_html}</a>'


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


def _body(markdown: str, destination: LinkDestination) -> str:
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
    for kind, lines in groupby(map(classify, markdown.splitlines()), key=lambda line: line[0]):
        if kind == "p":
            text = "\n".join(line for _, line in lines)
            blocks.append(f"<p>{_inline(text, destination)}</p>")
        elif kind == "hr":
            blocks.extend("<hr>" for _ in lines)
        elif kind in {"ul", "ol", "button-list"}:
            tag = "ul" if kind == "button-list" else kind
            attributes = ' class="button-list"' if kind == "button-list" else ""
            items = "\n".join(f"<li>{_inline(line, destination)}</li>" for _, line in lines)
            blocks.append(f"<{tag}{attributes}>\n{items}\n</{tag}>")
        elif kind:
            blocks.extend(f"<{kind}>{_inline(line, destination)}</{kind}>" for _, line in lines)
    return "\n".join(blocks)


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


def _navigation(nav: dict[str, YAMLValue], destination: LinkDestination) -> str:
    sections = []
    for index, item in enumerate(_items(nav["sections"])):
        section = _record(item)
        label = escape(str(section["label"]))
        links = "\n".join(f"<li>{_labeled_link(link, destination)}</li>" for link in _items(section["links"]))
        menu_id = f"nav-section-{index}"
        sections.append(
            f'<li class="nav-section"><button type="button" aria-expanded="false" '
            f'aria-controls="{menu_id}" hidden>{label}</button>\n'
            f'<ul id="{menu_id}" class="nav-links">\n{links}\n</ul></li>'
        )
    menus = "\n".join(sections)
    return f"""<header class="site-header">
<nav class="site-nav" aria-label="Main navigation">
  {_labeled_link(nav["brand"], destination)}
  <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-menu" hidden>Menu</button>
  <ul class="nav-sections" id="site-menu">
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
        url = escape(destination(str(region["href"])))
        return f'<a {attributes} href="{url}"></a>'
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
    page: Page, destination: LinkDestination, local_asset: LocalAsset | None = None,
) -> str:
    content = _body(page.markdown, destination)
    if not re.search(r"^# ", page.markdown, re.MULTILINE):
        content = f"<h1>{escape(page.title)}</h1>\n{content}"
    if "youtube_embed" in page.metadata:
        embed = str(page.metadata["youtube_embed"])
        url = local_asset(embed) if local_asset is not None else None
        if url is not None:
            content += f'\n<video class="video" src="{escape(url)}" controls aria-label="SignWriting video"></video>'
        else:
            content += f'\n<iframe class="video" src="{escape(embed)}" title="SignWriting video" allowfullscreen></iframe>'
    if "symbol_explorer" in page.metadata:
        content += "\n" + _symbol_explorer(_record(page.metadata["symbol_explorer"]), page.title, destination)
    return content


def _render(page: Page, navigation: str, content: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{escape(page.description)}">
  <title>{escape(page.title)}</title>
  <link rel="icon" href="favicon.ico">
  <link rel="stylesheet" href="assets/site.css">
  <script src="assets/site.js" defer></script>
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


def build_site(root: Path, output: Path, *, offline: OfflineOptions | None = None) -> int:
    """Build all content pages and copy their assets to the output directory."""
    content = root / "content"
    pages = [read_page(path) for path in sorted(content.glob("*.md"))]
    if not pages:
        raise ValueError(f"No Markdown pages found in {content}")
    try:
        nav = read_nav(content / "nav.yaml")
        destination: LinkDestination = _destination
        local_asset: LocalAsset | None = None
        if offline is not None:
            plan = AssetPlan(offline.include_youtube)
            for page in pages:
                collect = partial(plan.collect, section=str(page.metadata.get("section", "archive")), slug=page.slug)
                _page_content(page, partial(_record_links, collect), collect)
            collect_nav = partial(plan.collect, section="index", slug="index")
            _navigation(nav, partial(_record_links, collect_nav))
            if offline.dry_run:
                plan.describe()
                return len(pages)
            check_reference_output(root, output)
            for warning in plan.download(root, output, offline):
                print(f"Warning: {warning}", file=sys.stderr)

            def offline_destination(url: str) -> str:
                return plan.local_path(url) or _destination(url)

            destination = offline_destination
            local_asset = plan.local_path

        navigation = _navigation(nav, destination)
        documents = {}
        entries = []
        for page in pages:
            name = f"{page.slug}.html"
            article = _page_content(page, destination, local_asset)
            documents[name] = _render(page, navigation, article)
            entries.append(index_page(page, name, article))
    except KeyError as error:
        raise ValueError(f"Missing YAML field: {error}") from error

    indexes = search_files(entries)
    assets = root / "assets"
    copies = {source.name: source for source in (assets / "static").iterdir() if source.is_file()}
    shared_assets = ("site.css", "site.js", "symbol-explorer.js", "search.js")
    for source in [*(assets / name for name in shared_assets), *assets.glob("symbol-explorer/*.png")]:
        copies[source.relative_to(root).as_posix()] = source

    targets = [output / name for name in (*copies, *documents, *indexes, "sitemap.xml", "CNAME")]
    for target in (output, *targets):
        check_reference_output(root, target)
    for directory in {target.parent for target in targets}:
        directory.mkdir(parents=True, exist_ok=True)
    for path, source in copies.items():
        copyfile(source, output / path)
    for name, document in (documents | indexes).items():
        (output / name).write_text(document, encoding="utf-8")

    sitemap = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for name in documents:
        ElementTree.SubElement(ElementTree.SubElement(sitemap, "url"), "loc").text = f"https://{DOMAIN}/{name}"
    ElementTree.ElementTree(sitemap).write(output / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    (output / "CNAME").write_text(f"{DOMAIN}\n", encoding="utf-8")
    return len(documents)
