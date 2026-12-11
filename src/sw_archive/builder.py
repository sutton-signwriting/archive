"""Render the online SignWriting archive and its publishing files."""

from html import escape
from pathlib import Path
import re
from shutil import copy2, copytree
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree

from .parser import Page, YAMLValue, read_nav, read_page


DOMAIN = "m.signwriting.org"
INLINE = re.compile(
    r"\\(?P<escaped>.)|(?P<br><br>)|"
    r"\[(?P<label>(?:\\.|[^\]\\])*)\]\((?P<url>[^\s)]*)\)|"
    r"\*(?P<emphasis>(?:\\.|[^*\\])+?)\*"
)
LIST_ITEM = re.compile(r"^(?P<marker>[-*]|\d+\.) (?P<text>.*)$")
HEADING = re.compile(r"^(#{1,6}) (.+)$")


def _destination(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.hostname == DOMAIN and parsed.scheme in {"", "http", "https"}:
        return urlunsplit(("", "", parsed.path.lstrip("/") or "index.html", parsed.query, parsed.fragment))
    if url.startswith("http://www.signwriting.org/"):
        return "https://" + url.removeprefix("http://")
    return url


def _link(url: str, label_html: str) -> str:
    return f'<a href="{escape(_destination(url))}">{label_html}</a>'


def _inline(text: str) -> str:
    parts = []
    end = 0
    for match in INLINE.finditer(text):
        parts.append(escape(text[end:match.start()]))
        if match["escaped"] is not None:
            parts.append(escape(match["escaped"]))
        elif match["br"] is not None:
            parts.append("<br>")
        elif match["url"] is not None:
            parts.append(_link(match["url"], _inline(match["label"])))
        else:
            parts.append(f'<em>{_inline(match["emphasis"])}</em>')
        end = match.end()
    parts.append(escape(text[end:]))
    return "".join(parts)


def _body(markdown: str) -> str:
    blocks = []
    for block in re.split(r"\n\s*\n", markdown.strip()):
        if not block:
            continue
        if heading := HEADING.fullmatch(block):
            level = len(heading[1])
            blocks.append(f"<h{level}>{_inline(heading[2])}</h{level}>")
        elif block == "---":
            blocks.append("<hr>")
        elif all(items := list(map(LIST_ITEM.fullmatch, block.splitlines()))):
            entries = [item for item in items if item is not None]
            marker = entries[0]["marker"]
            tag = "ol" if marker.endswith(".") else "ul"
            attributes = ' class="button-list"' if marker == "-" else ""
            links = "\n".join(f'<li>{_inline(item["text"])}</li>' for item in entries)
            blocks.append(f"<{tag}{attributes}>\n{links}\n</{tag}>")
        else:
            blocks.append(f"<p>{_inline(block)}</p>")
    return "\n".join(blocks)


def _record(value: YAMLValue) -> dict[str, YAMLValue]:
    if not isinstance(value, dict):
        raise ValueError("Expected a YAML mapping")
    return value


def _items(value: YAMLValue) -> list[YAMLValue]:
    if not isinstance(value, list):
        raise ValueError("Expected a YAML list")
    return value


def _nav_link(value: YAMLValue) -> str:
    link = _record(value)
    return _link(str(link["href"]), escape(str(link["label"])))


def _navigation(nav: dict[str, YAMLValue]) -> str:
    sections = []
    for index, item in enumerate(_items(nav["sections"])):
        section = _record(item)
        label = escape(str(section["label"]))
        links = "\n".join(f"<li>{_nav_link(link)}</li>" for link in _items(section["links"]))
        menu_id = f"nav-section-{index}"
        sections.append(
            f'<li class="nav-section"><button type="button" aria-expanded="false" '
            f'aria-controls="{menu_id}" hidden>{label}</button>\n'
            f'<ul id="{menu_id}" class="nav-links">\n{links}\n</ul></li>'
        )
    menus = "\n".join(sections)
    return f"""<header class="site-header">
<nav class="site-nav" aria-label="Main navigation">
  {_nav_link(nav["brand"])}
  <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-menu" hidden>Menu</button>
  <ul class="nav-sections" id="site-menu">
    {menus}
  </ul>
</nav>
</header>"""


def _page_content(page: Page) -> str:
    content = _body(page.markdown)
    if not re.search(r"^# ", page.markdown, re.MULTILINE):
        content = f"<h1>{escape(page.title)}</h1>\n{content}"
    if "youtube_embed" in page.metadata:
        url = escape(str(page.metadata["youtube_embed"]))
        content += f'\n<iframe class="video" src="{url}" title="SignWriting video" allowfullscreen></iframe>'
    if "symbol_explorer" in page.metadata:
        explorer = _record(page.metadata["symbol_explorer"])
        image = escape(str(explorer["image"]))
        alt = escape(str(explorer.get("alt", page.title)))
        width, height = int(str(explorer["width"])), int(str(explorer["height"]))
        content += f'\n<img src="{image}" width="{width}" height="{height}" alt="{alt}">'
        # Keep the overview's group destinations usable until the interactive overlay is added.
        regions = [_record(area) for area in _items(explorer["areas"])]
        links = [f"<li>{_nav_link(region)}</li>" for region in regions if "href" in region]
        if links:
            content += '\n<ul class="button-list">\n' + "\n".join(links) + "\n</ul>"
    return content


def _render(page: Page, navigation: str) -> str:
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
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
{navigation}
<main id="main">
<article>
{_page_content(page)}
</article>
</main>
</body>
</html>
"""


def build_site(root: Path, output: Path) -> int:
    """Build all content pages and copy their assets to the output directory."""
    content = root / "content"
    pages = [read_page(path) for path in sorted(content.glob("*.md"))]
    if not pages:
        raise ValueError(f"No Markdown pages found in {content}")
    try:
        navigation = _navigation(read_nav(content / "nav.yaml"))
        documents = {f"{page.slug}.html": _render(page, navigation) for page in pages}
    except KeyError as error:
        raise ValueError(f"Missing YAML field: {error}") from error

    output.mkdir(parents=True, exist_ok=True)
    assets = root / "assets"
    copytree(assets / "static", output, dirs_exist_ok=True)
    copytree(assets / "symbol-explorer", output / "assets/symbol-explorer", dirs_exist_ok=True)
    for name in ("site.css", "site.js"):
        copy2(assets / name, output / "assets" / name)
    for name, document in documents.items():
        (output / name).write_text(document, encoding="utf-8")

    sitemap = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for name in documents:
        ElementTree.SubElement(ElementTree.SubElement(sitemap, "url"), "loc").text = f"https://{DOMAIN}/{name}"
    ElementTree.ElementTree(sitemap).write(output / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    (output / "CNAME").write_text(f"{DOMAIN}\n", encoding="utf-8")
    return len(documents)
