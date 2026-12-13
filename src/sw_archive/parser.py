"""Read the archive's Markdown pages and its small YAML subset."""

import json
import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import cast

type YAMLValue = str | int | list[YAMLValue] | dict[str, YAMLValue]
type Mapping = dict[str, YAMLValue]
type Line = tuple[int, str]


def _scalar(text: str) -> YAMLValue:
    if text.startswith(('"', "[")):
        return cast(YAMLValue, json.loads(text))
    if text.startswith("'") and text.endswith("'"):
        return text[1:-1].replace("''", "'")
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def _node(lines: deque[Line], indent: int) -> YAMLValue:
    if not lines or lines[0][0] != indent:
        raise ValueError(f"Expected a YAML value at indentation {indent}")
    if lines[0][1] == "-":
        items = []
        while lines and lines[0] == (indent, "-"):
            lines.popleft()
            items.append(_node(lines, indent + 2))
        return items

    fields: Mapping = {}
    while lines and lines[0][0] == indent and lines[0][1] != "-":
        _, line = lines.popleft()
        key, separator, text = line.partition(":")
        if not separator or not key or key in fields:
            raise ValueError(f"Invalid YAML field: {line!r}")
        if text.strip():
            fields[key] = _scalar(text.strip())
        elif lines and lines[0][0] == indent + 2:
            fields[key] = _node(lines, indent + 2)
        else:
            fields[key] = ""
    if not fields:
        raise ValueError(f"Expected a YAML mapping at indentation {indent}")
    return fields


def _read_yaml(text: str) -> Mapping:
    # The importer writes indented mappings, lists of mappings, and JSON-style
    # quoted strings and integer arrays. Plain and single-quoted values also work.
    lines: deque[Line] = deque()
    for line in text.splitlines():
        entry = line.lstrip(" ")
        if not entry or entry.startswith("#"):
            continue
        indent = len(line) - len(entry)
        if entry.startswith("- "):
            lines.append((indent, "-"))
            lines.append((indent + 2, entry[2:]))
        else:
            lines.append((indent, entry))
    result = _node(lines, 0) if lines else {}
    if lines or not isinstance(result, dict):
        raise ValueError("Expected a YAML mapping with two-space indentation")
    return result


@dataclass(frozen=True)
class Page:
    slug: str
    title: str
    description: str
    metadata: Mapping
    markdown: str


def read_page(path: Path) -> Page:
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        if not lines or lines[0] != "---":
            raise ValueError("Missing frontmatter")
        end = lines.index("---", 1)
        fields = _read_yaml("\n".join(lines[1:end]))
        if fields["slug"] != path.stem:
            raise ValueError(f"Slug must match filename {path.stem!r}")
        title, description = fields["title"], fields["description"]
        if not isinstance(title, str) or not isinstance(description, str):
            raise TypeError("Expected a title and description")
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path}: {error}") from error
    return Page(path.stem, title, description, fields, "\n".join(lines[end + 1:]))


def read_nav(path: Path) -> Mapping:
    try:
        return _read_yaml(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
