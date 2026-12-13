import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "work/reference/m_signwriting_org"


def run_import(reference: Path, output: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "sw_archive", "import", str(reference), "--out", str(output)],
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class ReferenceTags(HTMLParser):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self.tags: defaultdict[str, list[dict[str, str]]] = defaultdict(list)
        self.title = ""
        self.in_title = False
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags[tag].append({name: value or "" for name, value in attrs})
        if tag == "title" and len(self.tags[tag]) == 1:
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data


def reference_url(raw: str) -> str:
    # Compare destinations after the browser's treatment of legacy attribute whitespace.
    url = re.sub(r"[\t\r\n]", "", raw.strip())
    url = re.sub(r"^http://www\.signwriting\.org/", "https://www.signwriting.org/", url)
    return url.replace(" ", "%20")


def scalar_fields(lines: list[str], indent: str = "") -> dict[str, object]:
    """Read the JSON-compatible scalars in the importer's YAML subset."""
    fields = {}
    for line in lines:
        name, value = line.split(": ", 1)
        key = name.removeprefix(indent)
        if name != indent + key or not re.fullmatch(r"[a-z_]+", key) or key in fields:
            raise ValueError(f"Invalid or repeated YAML key: {line}")
        fields[key] = json.loads(value)
    return fields


def page_parts(path: Path) -> tuple[str, str]:
    opening, frontmatter, body = path.read_text(encoding="utf-8").split("---\n", 2)
    if opening:
        raise ValueError(f"Content appears before the frontmatter in {path}")
    return frontmatter, body


class ImportFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.reference = self.root / "reference"
        self.reference.mkdir()
        (self.reference / "navbar.html").write_text(
            '<nav><a class="navbar-brand" href="index.html">SignWriting</a></nav>',
            encoding="utf-8",
        )
        (self.reference / "favicon.ico").write_bytes(b"icon")
        (self.reference / "index.html").write_text(
            '<head><title>SignWriting</title><meta name="description" content="Site"></head>'
            '<body><h1>Welcome</h1><p>Learn &amp; write.</p><h2>Examples</h2>'
            '<p>Try these:<ol><li>First</li><li>Second</li></ol></p>'
            '<a href="http://www.signwriting.org/test file.pdf"><cite>Example</a>'
            '<iframe src="https://www.youtube.com/embed/example"></iframe></body>',
            encoding="utf-8",
        )

    def test_import_preserves_page_content_and_embed(self) -> None:
        output = self.root / "output"
        result = run_import(self.reference, output)
        self.assertEqual(result.returncode, 0, result.stderr)
        frontmatter, body = page_parts(output / "content/index.md")
        self.assertEqual(scalar_fields(frontmatter.splitlines()), {
            "title": "SignWriting",
            "description": "Site",
            "section": "index",
            "slug": "index",
            "youtube_embed": "https://www.youtube.com/embed/example",
        })
        self.assertEqual(body, (
            "\n# Welcome\n\nLearn & write.\n\n## Examples\n\nTry these:\n\n1. First\n2. Second\n\n"
            "- [*Example*](https://www.signwriting.org/test%20file.pdf)\n"
        ))

    def test_import_rejects_output_inside_reference_snapshot(self) -> None:
        result = run_import(self.reference, self.reference)
        self.assertEqual(result.returncode, 1)
        self.assertIn("overwrite the reference snapshot", result.stderr)
        self.assertFalse((self.reference / "content").exists())


@unittest.skipUnless(REFERENCE.is_dir(), "the local reference snapshot is unavailable")
class ReferenceImportTests(unittest.TestCase):
    output: Path

    @classmethod
    def setUpClass(cls) -> None:
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.output = Path(temporary.name)
        result = run_import(REFERENCE, cls.output)
        if result.returncode:
            raise AssertionError(result.stderr)

    def test_page_count_and_filenames_match_reference(self) -> None:
        expected = {
            path.stem for path in REFERENCE.glob("*.html")
            if path.name not in {"navbar.html", "showname.html"}
            and not path.name.startswith("google")
        }
        actual = {path.stem for path in (self.output / "content").glob("*.md")}
        self.assertEqual(len(actual), 243)
        self.assertEqual(actual, expected)

    def test_page_frontmatter_preserves_metadata(self) -> None:
        sections = {"index", "about", "community", "learning", "library", "news", "software", "symbol-explorer"}
        for page in (self.output / "content").glob("*.md"):
            with self.subTest(page=page.name):
                reference = ReferenceTags(REFERENCE / f"{page.stem}.html")
                frontmatter, _ = page_parts(page)
                fields = scalar_fields(frontmatter.split("symbol_explorer:\n")[0].splitlines())
                description = next(
                    (meta["content"] for meta in reference.tags["meta"] if meta.get("name") == "description"),
                    "",
                )
                section = "symbol-explorer" if page.stem.startswith("symbol-explorer-") else page.stem.split("-")[0]
                self.assertIn(section, sections)
                expected = {
                    "title": " ".join(reference.title.split()),
                    "description": description,
                    "section": section,
                    "slug": page.stem,
                }
                if reference.tags["iframe"]:
                    embed, = reference.tags["iframe"]
                    expected["youtube_embed"] = embed["src"]
                self.assertEqual(fields, expected)

    def test_all_page_links_match_the_reference(self) -> None:
        for page in (self.output / "content").glob("*.md"):
            with self.subTest(page=page.name):
                reference = ReferenceTags(REFERENCE / f"{page.stem}.html")
                frontmatter, body = page_parts(page)
                links = re.findall(r"\]\(([^()\s]+)\)", body)
                links.extend(json.loads(value) for value in re.findall(r"^ +href: (.+)$", frontmatter, re.MULTILINE))
                expected = [
                    reference_url(attrs["href"])
                    for attrs in reference.tags["a"] + reference.tags["area"]
                    if not attrs["href"].startswith("javascript:")
                ]
                self.assertEqual(links, expected)
                self.assertNotIn("http://www.signwriting.org/", "\n".join(links))

    def test_navigation_preserves_brand_and_six_dropdowns(self) -> None:
        nav = (self.output / "content/nav.yaml").read_text(encoding="utf-8")
        brand, sections = nav.removeprefix("brand:\n").split("sections:\n")
        self.assertEqual(
            scalar_fields(brand.splitlines(), indent="  "),
            {"label": "SignWriting", "href": "index.html"},
        )
        labels = [json.loads(label) for label in re.findall(r"^  - label: (.+)$", sections, re.MULTILINE)]
        self.assertEqual(labels, ["Software", "Library", "Learning", "Community", "News", "About"])
        menu_links = [
            json.loads(href) for href in re.findall(r"^        href: (.+)$", sections, re.MULTILINE)
        ]
        expected = [
            attrs["href"] for attrs in ReferenceTags(REFERENCE / "navbar.html").tags["a"]
            if attrs["class"] == "dropdown-item"
        ]
        self.assertEqual(menu_links, expected)

    def test_symbol_explorer_preserves_images_and_clickable_regions(self) -> None:
        pages = sorted((self.output / "content").glob("symbol-explorer-*.md"))
        self.assertEqual(len(pages), 31)
        for page in pages:
            with self.subTest(page=page.name):
                reference = ReferenceTags(REFERENCE / f"{page.stem}.html")
                frontmatter, _ = page_parts(page)
                symbol = frontmatter.split("symbol_explorer:\n")[1]
                image_fields, regions = symbol.split("  areas:\n")
                image, = reference.tags["img"]
                path = self.output / "assets/symbol-explorer" / image["src"]
                expected_image: dict[str, object] = {
                    "image": path.relative_to(self.output).as_posix(),
                    "width": int(image["width"]),
                    "height": int(image["height"]),
                }
                if "alt" in image:
                    expected_image["alt"] = image["alt"]
                self.assertEqual(scalar_fields(image_fields.splitlines(), indent="  "), expected_image)
                self.assertEqual(path.read_bytes(), (REFERENCE / image["src"]).read_bytes())
                items = re.split(r"^    - ", regions, flags=re.MULTILINE)
                self.assertEqual(items.pop(0), "")
                expected_regions = []
                for attrs in reference.tags["area"]:
                    area: dict[str, object] = {
                        "shape": attrs["shape"],
                        "coords": [int(coord) for coord in attrs["coords"].split(",")],
                        "label": attrs["alt"],
                    }
                    if not attrs["href"].startswith("javascript:"):
                        area["href"] = attrs["href"]
                    expected_regions.append(area)
                actual_regions = [
                    scalar_fields(("      " + item).splitlines(), indent="      ") for item in items
                ]
                self.assertEqual(actual_regions, expected_regions)

    def test_copies_only_expected_static_assets(self) -> None:
        assets = self.output / "assets"
        static = list((assets / "static").iterdir())
        self.assertEqual(
            {path.name for path in static},
            {"favicon.ico", "google0484fa880f913e59.html", "googlee8195ea1d72f5a3a.html"},
        )
        self.assertEqual(len(list((assets / "symbol-explorer").iterdir())), 31)
        for path in static:
            self.assertEqual(path.read_bytes(), (REFERENCE / path.name).read_bytes())
        self.assertFalse(list(self.output.rglob(".htaccess")))


if __name__ == "__main__":
    unittest.main()
