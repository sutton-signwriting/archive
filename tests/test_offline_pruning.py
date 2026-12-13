"""Verify that an offline build publishes only usable destinations."""

import json
import re
from pathlib import Path
from shutil import copyfile
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

from tests.test_builder import ROOT, PageTags, run_build
from tests.test_offline import OfflineBuildFixture


class OfflinePruningTests(OfflineBuildFixture):
    def test_removes_unavailable_links_and_embeds(self) -> None:
        (self.fixtures / "book.pdf").write_bytes(b"%PDF-local")
        self.page(
            "index",
            f"# Home\n\n- [Read]({self.origin}/book.pdf)\n"
            f"- [Failed file]({self.origin}/missing.pdf)\n"
            f"- [External site]({self.origin}/catalog)\n"
            "- [Watch](https://youtu.be/rU-aJQw01C4)\n"
            f"\nSee [the catalog]({self.origin}/catalog) for more information.",
            'youtube_embed: "https://www.youtube.com/embed/rU-aJQw01C4"\n',
        )

        self.build()

        self.assertEqual(
            self.destinations("index.html"), ["#main", "index.html", "all-pages.html", "files/library/index/book.pdf"],
        )
        self.assertEqual(self.destinations("index.html", "iframe", "src"), [])
        html = (self.output / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("Failed file", html)
        self.assertNotIn("<li></li>", html)
        self.assertIn("for more information.", html)
        self.assertCountEqual(self.requests, ["/book.pdf", "/missing.pdf"])

    def test_prunes_empty_pages_and_their_links_from_every_output(self) -> None:
        self.page("index", "- [Hub](hub.html)\n- [FAQ](/faq.html?ref=home#main)\n- [Grid](grid.html)")
        self.page("hub", "# Hub\n\n- [Topics](topics.html)")
        self.page("topics", "# Topics\n\n[Leaf](https://m.signwriting.org/leaf.html?ref=hub#main)")
        self.page("leaf", f"# Leaf\n\n- [Missing handout]({self.origin}/missing.pdf)")
        self.page("faq", "# FAQ\n\nSignWriting records signed languages.")
        self.page(
            "grid", "# Symbols",
            'symbol_explorer:\n  image: assets/symbol-explorer/grid.png\n  width: 100\n  height: 100\n'
            '  areas:\n    - shape: rect\n      coords: [0, 0, 50, 50]\n      label: A symbol\n',
        )
        grids = self.root / "assets/symbol-explorer"
        grids.mkdir()
        copyfile(next((ROOT / "assets/symbol-explorer").glob("*.png")), grids / "grid.png")
        (self.root / "assets/static/favicon.ico").write_bytes(b"icon")
        (self.content / "nav.yaml").write_text(
            "brand:\n  label: Archive\n  href: index.html\n"
            "sections:\n"
            "  - label: Removed menu\n    links:\n      - label: Hub\n        href: hub.html\n"
            "  - label: Kept menu\n    links:\n      - label: Leaf\n        href: leaf.html\n"
            "      - label: FAQ\n        href: faq.html\n",
            encoding="utf-8",
        )
        online = run_build(self.root, self.output)
        self.assertEqual(online.returncode, 0, online.stderr)
        self.assertTrue((self.output / "hub.html").exists())

        self.build()

        content = {"index.html", "faq.html", "grid.html"}
        kept = content | {"all-pages.html"}
        listing = (self.output / "all-pages.html").read_text(encoding="utf-8").split("<article>")[1]
        self.assertCountEqual(re.findall(r'href="([^"]+)"', listing), content)
        self.assertFalse((self.output / "assets/site.js").exists())
        self.assertEqual({path.name for path in self.output.glob("*.html")}, kept)
        self.assertIn("faq.html?ref=home#main", self.destinations("index.html"))
        home = (self.output / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("Removed menu", home)
        self.assertIn("Kept menu", home)
        sitemap = ElementTree.parse(self.output / "sitemap.xml")
        self.assertEqual(
            {loc.text for loc in sitemap.findall(".//{*}loc")},
            {"https://m.signwriting.org/" + name for name in kept},
        )
        index = (self.output / "search-index.json").read_text(encoding="utf-8")
        script = (self.output / "search-index.js").read_text(encoding="utf-8")
        self.assertEqual({entry["url"] for entry in json.loads(index)}, content)
        self.assertEqual(json.loads(script.removeprefix("const archiveSearchIndex = ").strip().rstrip(";")),
                         json.loads(index))
        for name in kept:
            page = self.output / name
            for _, attrs in PageTags(page).tags:
                for attribute in ("href", "src"):
                    if href := attrs.get(attribute):
                        with self.subTest(page=name, href=href):
                            parsed = urlsplit(href)
                            self.assertFalse(parsed.scheme or parsed.netloc)
                            resolved = urlsplit(urljoin(page.as_uri(), href))
                            self.assertTrue(Path(unquote(resolved.path)).is_file())

    def test_reports_downloads_cache_hits_failures_skips_and_pruned_pages(self) -> None:
        (self.fixtures / "book.pdf").write_bytes(b"%PDF-local")
        website = f"{self.origin}/catalog"
        self.page("index", f"- [Read]({self.origin}/book.pdf)\n- [Website]({website})\n- [Leaf](leaf.html)")
        self.page(
            "leaf", f"- [Unavailable]({self.origin}/missing.pdf)\n- [Website]({website})\n"
            "- [Watch](https://youtu.be/rU-aJQw01C4)",
        )

        first = self.build()
        report = self.output / "offline-report.json"
        expected = {"downloaded": 1, "cached": 0, "failed": 1, "skipped_external": 2, "pruned_pages": 1}
        self.assertEqual(json.loads(report.read_text(encoding="utf-8")), expected)
        self.assertIn("1 downloaded, 0 cached, 1 failed, 2 skipped external, 1 pruned page(s)", first.stdout)

        second = self.build()
        self.assertEqual(json.loads(report.read_text(encoding="utf-8")), expected | {"downloaded": 0, "cached": 1})
        self.assertIn("0 downloaded, 1 cached, 1 failed, 2 skipped external, 1 pruned page(s)", second.stdout)
        self.assertCountEqual(self.requests, ["/book.pdf", "/missing.pdf", "/missing.pdf"])

    def test_prunes_link_lists_with_only_an_introduction_or_empty_formatting(self) -> None:
        self.page("index", "- [Publications](publications.html)\n- [Download](download.html)\n- [Hub](hub.html)")
        self.page("publications", f"# Publications\n\nSelected publications:\n\n- [Article]({self.origin}/article)")
        self.page("download", f"# Download\n\n- *[Missing]({self.origin}/missing.pdf)*<br>")
        self.page("hub", "# Hub\n\n## [Read the FAQ](faq.html)")
        self.page("faq", "SignWriting records signed languages.\n\n- An example of prose in a list.")

        self.build()

        self.assertEqual({path.name for path in self.output.glob("*.html")}, {"index.html", "hub.html", "faq.html", "all-pages.html"})
        self.assertIn("faq.html", self.destinations("hub.html"))

    def test_cleans_up_removed_source_pages_and_missing_fragments(self) -> None:
        self.page("index", "- [FAQ](faq.html#missing)\n- [Top](faq.html#main)\n- [Old](old.html)")
        self.page("faq", "SignWriting records signed languages. [Read above](#missing)")
        self.page("old", f"[Old link]({self.origin}/catalog)")
        online = run_build(self.root, self.output)
        self.assertEqual(online.returncode, 0, online.stderr)
        (self.content / "old.md").unlink()
        (self.output / "unmanaged.html").write_text("Outside the build", encoding="utf-8")

        self.build()

        self.assertFalse((self.output / "old.html").exists())
        self.assertTrue((self.output / "unmanaged.html").is_file())
        self.assertEqual(self.destinations("index.html"), ["#main", "index.html", "all-pages.html", "faq.html", "faq.html#main"])
        self.assertEqual(self.destinations("faq.html"), ["#main", "index.html", "all-pages.html", "faq.html"])
