"""Generate the search index from built page content."""

import json
from html.parser import HTMLParser
from typing import TypedDict

from .parser import Page


class SearchEntry(TypedDict):
    url: str
    title: str
    description: str
    section: str
    headings: list[str]
    linkLabels: list[str]


class _SearchText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.headings: list[str] = []
        self.labels: list[str] = []
        self._open: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "br":
            self.handle_data(" ")
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6", "a"} or (
            tag == "button" and "symbol-region" in (attributes.get("class") or "").split()
        ):
            label = attributes.get("aria-label")
            self._open[tag] = [label] if label else []

    def handle_data(self, data: str) -> None:
        for text in self._open.values():
            text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in self._open:
            label = " ".join("".join(self._open.pop(tag)).split())
            if label:
                collection = self.labels if tag in {"a", "button"} else self.headings
                collection.append(label)


def index_page(page: Page, url: str, content: str) -> SearchEntry:
    """Index headings, links and named symbol regions in the rendered article."""
    text = _SearchText()
    text.feed(content)
    text.close()
    return {
        "url": url,
        "title": page.title,
        "description": page.description,
        "section": str(page.metadata["section"]),
        "headings": list(dict.fromkeys(text.headings)),
        "linkLabels": list(dict.fromkeys(text.labels)),
    }


def search_files(entries: list[SearchEntry]) -> dict[str, str]:
    """Emit the same index as JSON and a script that also loads over file URLs."""
    data = json.dumps(entries, separators=(",", ":"))
    return {
        "search-index.json": data + "\n",
        "search-index.js": f"const archiveSearchIndex = {data};\n",
    }
