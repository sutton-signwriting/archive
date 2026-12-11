"""One-time conversion of the legacy SignWriting website snapshot."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser
from itertools import groupby
import json
from pathlib import Path
import re
from shutil import copyfile
from typing import NamedTuple
from urllib.parse import quote


VOID_TAGS = {"area", "br", "hr", "img", "input", "link", "meta"}
BLOCK_TAGS = {"div", "h1", "h2", "hr", "ol", "p", "ul"}
EXPLORER_ASSETS = "assets/symbol-explorer"


@dataclass
class Element:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list["Element | str"] = field(default_factory=list)

    def find(self, tag: str) -> Iterator["Element"]:
        for child in self.children:
            if isinstance(child, Element):
                if child.tag == tag:
                    yield child
                yield from child.find(tag)


class LegacyHTML(HTMLParser):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self.root = Element("document")
        self._open = [self.root]
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # The legacy HTML sometimes starts a list before closing its paragraph.
        if tag in BLOCK_TAGS:
            self.handle_endtag("p")
        node = Element(tag, {name: value or "" for name, value in attrs})
        self._open[-1].children.append(node)
        if tag not in VOID_TAGS:
            self._open.append(node)

    def handle_endtag(self, tag: str) -> None:
        # Closing an ancestor also closes the legacy tags it left open.
        for index in range(len(self._open) - 1, 0, -1):
            if self._open[index].tag == tag:
                del self._open[index:]
                break

    def handle_data(self, data: str) -> None:
        self._open[-1].children.append(data)


def _space(text: str) -> str:
    return re.sub(r"[ \t\r\n\f]+", " ", text)


def _plain_text(element: Element) -> str:
    return "".join(
        child if isinstance(child, str) else _plain_text(child)
        for child in element.children
    )


def _href(url: str) -> str:
    # Browsers trim surrounding whitespace, remove tabs/newlines and encode spaces.
    url = url.strip().translate(str.maketrans("", "", "\t\n\r"))
    old_prefix = "http://www.signwriting.org/"
    if url.startswith(old_prefix):
        return "https://www.signwriting.org/" + url.removeprefix(old_prefix)
    return url


def _inline(content: Element | str) -> str:
    if isinstance(content, str):
        return re.sub(r"([\\`*_\[\]<>])", r"\\\1", _space(content))
    if content.tag == "br":
        return "<br>"
    text = "".join(map(_inline, content.children))
    if content.tag in {"cite", "em"} and text.strip():
        return re.sub(r"^( *)(.*?)( *)$", r"\1*\2*\3", text)
    if content.tag == "a":
        url = quote(_href(content.attrs["href"]), safe=":/?#[]@!$&'*+,;=%-._~")
        return f"[{text.strip()}]({url})"
    return text


class MarkdownBlock(NamedTuple):
    text: str
    is_button: bool = False


def _body_blocks(container: Element) -> Iterator[MarkdownBlock]:
    for child in container.children:
        if isinstance(child, str):
            if child.strip():
                yield MarkdownBlock(_inline(child).strip())
            continue
        tag = child.tag
        if tag == "div":
            yield from _body_blocks(child)
        elif tag in {"h1", "h2", "p"}:
            text = _inline(child).strip()
            if tag.startswith("h"):
                text = "#" * int(tag[1]) + " " + text
            if text:
                yield MarkdownBlock(text)
        elif tag == "a":
            yield MarkdownBlock("- " + _inline(child), is_button=True)
        elif tag in {"ul", "ol"}:
            items = []
            for index, item in enumerate(child.find("li"), 1):
                # Use a different bullet from button links to keep adjacent lists separate.
                marker = f"{index}." if tag == "ol" else "*"
                items.append(f"{marker} {_inline(item).strip()}")
            yield MarkdownBlock("\n".join(items))
        elif tag == "hr":
            yield MarkdownBlock("---")


def _markdown_body(body: Element) -> str:
    blocks = []
    for is_button, entries in groupby(_body_blocks(body), key=lambda block: block.is_button):
        separator = "\n" if is_button else "\n\n"
        blocks.append(separator.join(block.text for block in entries))
    return "\n\n".join(blocks)


type Scalar = str | int | list[int]


def _yaml_fields(fields: dict[str, Scalar], prefix: str = "") -> list[str]:
    return [f"{prefix}{name}: {json.dumps(value, ensure_ascii=False)}" for name, value in fields.items()]


def _yaml_item(fields: dict[str, Scalar], indent: str = "") -> list[str]:
    first, *rest = _yaml_fields(fields)
    return [f"{indent}- {first}", *(f"{indent}  {line}" for line in rest)]


def _explorer_fields(body: Element) -> list[str]:
    image = next(body.find("img")).attrs
    fields: dict[str, Scalar] = {
        "image": f"{EXPLORER_ASSETS}/{image['src']}",
        "width": int(image["width"]),
        "height": int(image["height"]),
    }
    if "alt" in image:
        fields["alt"] = image["alt"]
    lines = ["symbol_explorer:", *_yaml_fields(fields, "  "), "  areas:"]
    for area in body.find("area"):
        region: dict[str, Scalar] = {
            "shape": area.attrs["shape"],
            "coords": [int(coord) for coord in area.attrs["coords"].split(",")],
            "label": area.attrs["alt"],
        }
        if "onclick" not in area.attrs:
            region["href"] = _href(area.attrs["href"])
        lines.extend(_yaml_item(region, "    "))
    return lines


def _page_markdown(path: Path) -> str:
    document = LegacyHTML(path).root
    head = next(document.find("head"))
    body = next(document.find("body"))
    slug = path.stem
    section = "symbol-explorer" if slug.startswith("symbol-explorer-") else slug.split("-")[0]
    description = next(
        (meta.attrs["content"] for meta in head.find("meta") if meta.attrs.get("name") == "description"),
        "",
    )
    fields: dict[str, Scalar] = {
        "title": _space(_plain_text(next(head.find("title")))).strip(),
        "description": description,
        "section": section,
        "slug": slug,
    }
    iframe = next(body.find("iframe"), None)
    if iframe is not None:
        fields["youtube_embed"] = iframe.attrs["src"]

    frontmatter = _yaml_fields(fields)
    if section == "symbol-explorer":
        frontmatter.extend(_explorer_fields(body))
    markdown = _markdown_body(body)
    return "\n".join(["---", *frontmatter, "---", "", markdown]).rstrip() + "\n"


def _nav_link(anchor: Element) -> dict[str, Scalar]:
    return {"label": _space(_plain_text(anchor)).strip(), "href": _href(anchor.attrs["href"])}


def _navigation(path: Path) -> str:
    nav = LegacyHTML(path).root
    brand = next(anchor for anchor in nav.find("a") if anchor.attrs.get("class") == "navbar-brand")
    lines = ["brand:", *_yaml_fields(_nav_link(brand), "  "), "sections:"]
    for item in nav.find("li"):
        toggle, *links = item.find("a")
        lines.extend(_yaml_item({"label": _plain_text(toggle).strip()}, "  "))
        lines.append("    links:")
        for link in links:
            lines.extend(_yaml_item(_nav_link(link), "      "))
    return "\n".join(lines) + "\n"


def import_reference(reference: Path, output: Path) -> int:
    """Import a legacy snapshot into content/ and assets/ under output."""
    reference = reference.resolve(strict=True)
    verification_files = sorted(reference.glob("google*.html"))
    excluded = {"navbar.html", "showname.html", *(path.name for path in verification_files)}
    pages = [path for path in sorted(reference.glob("*.html")) if path.name not in excluded]
    if not pages:
        raise ValueError(f"No legacy pages found in {reference}")

    documents = {Path("content/nav.yaml"): _navigation(reference / "navbar.html")}
    for page in pages:
        documents[Path("content", page.stem + ".md")] = _page_markdown(page)
    assets = {
        Path("assets/static", source.name): source
        for source in [reference / "favicon.ico", *verification_files]
    }
    assets.update({
        Path(EXPLORER_ASSETS, source.name): source
        for source in sorted(reference.glob("symbol-explorer-*.png"))
    })

    targets = [output / relative for relative in (*documents, *assets)]
    for target in targets:
        if target.resolve().is_relative_to(reference):
            raise ValueError(f"Output would overwrite the reference snapshot: {target}")
    for directory in {target.parent for target in targets}:
        directory.mkdir(parents=True, exist_ok=True)
    for relative, markdown in documents.items():
        (output / relative).write_text(markdown, encoding="utf-8")
    for relative, source in assets.items():
        copyfile(source, output / relative)
    return len(pages)
