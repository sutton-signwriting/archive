"""Test the online build through the command line and its generated pages."""

import json
import os
import re
import subprocess
import sys
import unittest
from functools import partial
from html import unescape
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "work/reference/m_signwriting_org"
SITE = "https://m.signwriting.org/"


def run_build(root: Path, output: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "sw_archive", "build", "--out", str(output)],
        cwd=root,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        check=False, capture_output=True,
        text=True,
    )


class PageTags(HTMLParser):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))


class OnlineBuildTests(unittest.TestCase):
    output: Path
    reference_areas: dict[str, list[dict[str, str | None]]]

    @classmethod
    def setUpClass(cls) -> None:
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.output = Path(temp.name) / "archive"
        build = run_build(ROOT, cls.output)
        if build.returncode:
            raise RuntimeError(build.stderr)
        cls.reference_areas = {
            page.stem: [attrs for tag, attrs in PageTags(page).tags if tag == "area"]
            for page in sorted(REFERENCE.glob("symbol-explorer-*.html"))
        }

    def test_online_build_preserves_all_page_filenames_and_publishing_files(self) -> None:
        expected = {path.with_suffix(".html").name for path in (ROOT / "content").glob("*.md")}
        self.assertEqual(len(expected), 243)
        expected.add("all-pages.html")
        static = ROOT / "assets/static"
        self.assertEqual(
            {path.name for path in self.output.glob("*.html")},
            expected | {path.name for path in static.glob("*.html")},
        )
        sitemap = ElementTree.parse(self.output / "sitemap.xml").getroot()
        namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        self.assertEqual(sitemap.tag, namespace + "urlset")
        urls = [loc.text for loc in sitemap.findall(f"{namespace}url/{namespace}loc")]
        self.assertCountEqual(urls, [SITE + name for name in expected])
        self.assertEqual((self.output / "CNAME").read_text(encoding="utf-8").strip(), "m.signwriting.org")
        for source in static.iterdir():
            self.assertEqual((self.output / source.name).read_bytes(), source.read_bytes())
        images = list((ROOT / "assets/symbol-explorer").glob("*.png"))
        self.assertEqual(len(images), 31)
        for image in images:
            relative = image.relative_to(ROOT)
            self.assertEqual((self.output / relative).read_bytes(), image.read_bytes())

    def test_internal_links_resolve_and_pages_use_semantic_layout(self) -> None:
        self.assertFalse((self.output / "assets/site.js").exists())
        pages = [self.output / source.with_suffix(".html").name for source in (ROOT / "content").glob("*.md")]
        for page in [*pages, self.output / "all-pages.html"]:
            with self.subTest(page=page.name):
                parsed = PageTags(page)
                self.assertIn(("a", {"href": "all-pages.html"}), parsed.tags)
                self.assertFalse(any(attrs.get("src") == "assets/site.js" for _, attrs in parsed.tags))
                for landmark in ("header", "nav", "main", "article"):
                    self.assertEqual(sum(tag == landmark for tag, _ in parsed.tags), 1)
                stylesheets = [attrs.get("href") for tag, attrs in parsed.tags
                               if tag == "link" and attrs.get("rel") == "stylesheet"]
                self.assertEqual(stylesheets, ["assets/site.css"])
                for _, attrs in parsed.tags:
                    for attr in ("href", "src"):
                        if not (destination := attrs.get(attr)):
                            continue
                        url = urlsplit(urljoin(SITE + page.name, destination))
                        if url.hostname == "m.signwriting.org":
                            self.assertNotIn(".php", url.path.lower(), destination)
                            target = unquote(url.path.lstrip("/")) or "index.html"
                            self.assertTrue((self.output / target).is_file(), destination)

    def test_all_pages_groups_content_by_section(self) -> None:
        entries = json.loads((self.output / "search-index.json").read_text(encoding="utf-8"))
        html = (self.output / "all-pages.html").read_text(encoding="utf-8")
        article = html.split("<article>")[1].split("</article>")[0]
        groups = re.findall(r"<h2>(.*?)</h2>\s*<ul[^>]*>(.*?)</ul>", article, re.DOTALL)
        sections = {entry["section"] for entry in entries}
        self.assertCountEqual([heading for heading, _ in groups], [s.replace("-", " ").title() for s in sections])
        for heading, group in groups:
            expected = [
                (entry["url"], entry["title"], entry["description"]) for entry in entries
                if entry["section"].replace("-", " ").title() == heading
            ]
            items = re.findall(r'<li><a href="(.*?)">(.*?)</a> — (.*?)</li>', group)
            self.assertCountEqual([(url, unescape(title), unescape(desc)) for url, title, desc in items], expected)

    def test_delegs_and_document_archive_links(self) -> None:
        for slug in ("community-projects", "software-community-delegs"):
            html = (self.output / f"{slug}.html").read_text(encoding="utf-8")
            self.assertIn('href="https://www.delegs.de/delegs-editor"', html)
            self.assertNotIn("https://delegs.de/", html)
        archive = (self.output / "library-archive.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'href="(https://www.signwriting.org/archive/[^"]*)"', archive),
                         ["https://www.signwriting.org/archive/index.html"])
        self.assertIn("swXXXX", archive)
        self.assertIn("swsXXXX", archive)

    def test_search_index_covers_all_content_pages_and_fields(self) -> None:
        entries = json.loads((self.output / "search-index.json").read_text(encoding="utf-8"))
        expected = [path.with_suffix(".html").name for path in (ROOT / "content").glob("*.md")]
        self.assertEqual(len(expected), 243)
        self.assertCountEqual([entry["url"] for entry in entries], expected)
        pages = {entry["url"]: entry for entry in entries}
        basics = pages["library-textbooks-basics.html"]
        self.assertEqual(basics["title"], "SignWriting Basics")
        self.assertEqual(basics["description"], "This book offers a brief introduction to SignWriting")
        self.assertEqual(basics["section"], "library")
        self.assertIn("SignWriting Basics", basics["headings"])
        self.assertIn("Portuguese edition American Sign Language examples", basics["linkLabels"])
        self.assertEqual(pages["learning-faq.html"]["title"], "Frequently Asked Questions")
        self.assertIn("Index on Circle", pages["symbol-explorer-group-1.html"]["linkLabels"])
        self.assertNotIn("Close", pages["symbol-explorer-group-1.html"]["linkLabels"])

    def test_search_matches_known_queries_against_the_generated_index(self) -> None:
        node = which("node")
        if not node:
            self.skipTest("Node.js unavailable for the JavaScript unit test.")
        script = """
const fs = require("node:fs");
const vm = require("node:vm");
const index = JSON.parse(fs.readFileSync("search-index.json", "utf8"));
const find = vm.runInNewContext(
  fs.readFileSync("assets/search.js", "utf8") + "\\ncreateArchiveSearch(index)", { index }
);
const queries = process.argv.slice(1);
console.log(JSON.stringify(queries.map(query => find(query).map(result => result.page.url))));
"""
        result = subprocess.run(
            [node, "-e", script, "signwriting basics", "FAQ", "Index on Circle", "zz-no-such-page"],
            cwd=self.output, check=False, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        basics, faq, symbol, missing = json.loads(result.stdout)
        self.assertTrue(basics and basics[0] == "library-textbooks-basics.html", basics)
        self.assertTrue(faq and faq[0] == "learning-faq.html", faq)
        self.assertTrue(symbol and symbol[0] == "symbol-explorer-group-1.html", symbol)
        self.assertEqual(missing, [])

    def test_pages_and_site_assets_have_no_legacy_dependencies(self) -> None:
        legacy = re.compile(r"\b(?:bootstrap|jquery|popper|imageMapResizer|jsPanel)\b|<\?php", re.IGNORECASE)
        pages = [self.output / source.with_suffix(".html").name for source in (ROOT / "content").glob("*.md")]
        scripts = sorted((self.output / "assets").glob("*.js"))
        for path in [*pages, self.output / "assets/site.css", *scripts]:
            with self.subTest(file=path.name):
                self.assertNotRegex(path.read_text(encoding="utf-8"), legacy)

    def test_symbol_explorer_regions_match_the_reference_snapshot(self) -> None:
        if not REFERENCE.is_dir():
            self.skipTest("Reference snapshot unavailable")
        self.assertEqual(len(self.reference_areas), 31)
        for slug, legacy in self.reference_areas.items():
            with self.subTest(page=slug):
                regions = [
                    (tag, attrs) for tag, attrs in PageTags(self.output / f"{slug}.html").tags
                    if "symbol-region" in (attrs.get("class") or "").split()
                ]
                self.assertEqual(len(regions), len(legacy))
                for (tag, region), area in zip(regions, legacy, strict=True):
                    self.assertEqual(region.get("aria-label"), area.get("alt"))
                    if slug == "symbol-explorer-groups":
                        self.assertEqual((tag, region.get("href")), ("a", area.get("href")))
                    else:
                        self.assertEqual((tag, region.get("type")), ("button", "button"))

    def test_nav_and_symbol_explorer_in_headless_chromium(self) -> None:
        harness = self.output.parent / "browser-test.html"
        region_counts = {slug: len(areas) for slug, areas in self.reference_areas.items()}
        harness.write_text(
            BROWSER_HARNESS + BROWSER_TEST.replace("REFERENCE_REGION_COUNTS", json.dumps(region_counts)),
            encoding="utf-8",
        )
        self.check_in_chromium(harness.as_uri(), "--allow-file-access-from-files")

    def test_scriptless_nav_and_enhanced_search_over_file_and_http_in_headless_chromium(self) -> None:
        harness = self.output.parent / "search-test.html"
        harness.write_text(BROWSER_HARNESS + SEARCH_BROWSER_TEST, encoding="utf-8")
        with self.subTest(protocol="file"):
            self.check_in_chromium(harness.as_uri(), "--allow-file-access-from-files")

        handler = partial(SimpleHTTPRequestHandler, directory=str(harness.parent))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            worker = Thread(target=server.serve_forever)
            worker.start()
            try:
                with self.subTest(protocol="http"):
                    self.check_in_chromium(f"http://127.0.0.1:{server.server_port}/{harness.name}")
            finally:
                server.shutdown()
                worker.join()

    def check_in_chromium(self, url: str, *flags: str) -> None:
        configured = os.environ.get("CHROMIUM_PATH")
        cached = (
            Path.home() / ".cache/ms-playwright/chromium_headless_shell-1187/chrome-linux/headless_shell"
        )
        browser = configured or (str(cached) if cached.is_file() else which("chromium") or which("chromium-browser"))
        if not browser:
            self.skipTest("Headless Chromium unavailable. Set CHROMIUM_PATH to its executable.")

        # A file harness needs permission to inspect its iframes. The search
        # harness also checks that the page never fetches the search index.
        result = subprocess.run(
            [
                browser, "--headless", "--no-sandbox", "--disable-gpu",
                "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                "--virtual-time-budget=10000", "--dump-dom", *flags, url,
            ],
            timeout=30,
            check=False, capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('<output id="result">PASS</output>', result.stdout.partition("<script>")[0])


class BuildFixtureTests(unittest.TestCase):
    def test_heading_and_button_list_need_no_blank_line_between_them(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").symlink_to(ROOT / "assets", target_is_directory=True)
            (root / "content").mkdir()
            (root / "content/nav.yaml").symlink_to(ROOT / "content/nav.yaml")
            (root / "content/index.md").write_text(
                "---\ntitle: Example\ndescription: Fixture\nsection: index\nslug: index\n---\n"
                "# Example\n- [Read more](about-overview.html)\n",
                encoding="utf-8",
            )
            output = root / "dist"
            build = run_build(root, output)
            self.assertEqual(build.returncode, 0, build.stderr)
            page = (output / "index.html").read_text(encoding="utf-8")
            self.assertIn('<h1>Example</h1>\n<ul class="button-list">', page)
            self.assertIn('<li><a href="about-overview.html">Read more</a></li>', page)

    def test_build_rejects_output_that_would_overwrite_the_reference_snapshot(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("content", "assets"):
                (root / name).symlink_to(ROOT / name, target_is_directory=True)
            reference = root / "work/reference/m_signwriting_org"
            reference.mkdir(parents=True)
            original = reference / "index.html"
            original.write_text("Legacy snapshot", encoding="utf-8")
            output = root / "build"
            output.mkdir()
            (output / "index.html").symlink_to(original)

            for target in (reference, output):
                with self.subTest(target=target):
                    build = run_build(root, target)
                    self.assertEqual(build.returncode, 1, build.stderr)
                    self.assertIn("reference snapshot", build.stderr)
                    self.assertEqual(original.read_text(encoding="utf-8"), "Legacy snapshot")
                    self.assertEqual(list(reference.iterdir()), [original])


BROWSER_HARNESS = """<!doctype html>
<meta charset="utf-8">
<title>SignWriting archive browser test</title>
<output id="result">Waiting for Chromium</output>
<script>
const result = document.getElementById("result");

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function waitForLoad(frame) {
  return new Promise(resolve => {
    let done = false;
    const finish = () => {
      if (!done) {
        done = true;
        clearInterval(poll);
        resolve();
      }
    };
    frame.addEventListener("load", finish, {once: true});
    // Full Chrome headless can hold window.load when an external iframe is blocked by host-resolver-rules.
    const poll = setInterval(() => {
      try {
        const doc = frame.contentDocument;
        if (
          doc &&
          doc.location.href !== "about:blank" &&
          doc.readyState !== "loading" &&
          doc.querySelector("main iframe[src^='https://']")
        ) {
          setTimeout(finish, 50);
        }
      } catch {}
    }, 20);
  });
}

async function loadPage(width, page, scripts = true) {
  // An iframe sets the layout viewport below Chromium's minimum window width.
  const frame = document.createElement("iframe");
  // Keep the harness able to inspect the page while blocking scripts inside it.
  if (!scripts) frame.setAttribute("sandbox", "allow-same-origin");
  frame.style.cssText = `width:${width}px;height:900px;border:0;display:block`;
  const loaded = waitForLoad(frame);
  frame.src = `archive/${page}.html`;
  document.body.append(frame);
  frame.getBoundingClientRect();
  await loaded;
  return frame;
}

async function navigateToTextbooks(frame, width) {
  const doc = frame.contentDocument;
  const library = [...doc.querySelectorAll("nav details > summary")].find(s => s.textContent === "Library");
  const textbooks = library.parentElement.querySelector('a[href="library-textbooks.html"]');
  const visible = element => element.checkVisibility();
  check(visible(library) && !visible(textbooks), "Unexpected initial Library state");
  library.click();
  check(visible(textbooks) && doc.documentElement.scrollWidth <= width, "Library did not fit");
  library.click();
  check(!visible(textbooks), "Library did not close");
  library.click();
  const targetLoaded = waitForLoad(frame);
  textbooks.click();
  await targetLoaded;
  check(frame.contentWindow.location.pathname.endsWith("/library-textbooks.html"), "Link did not navigate");
  frame.remove();
}

function report(run) {
  window.addEventListener("DOMContentLoaded", () => {
    run().then(() => result.textContent = "PASS", error => result.textContent = error.message);
  });
}
"""

BROWSER_TEST = """
const referenceRegionCounts = REFERENCE_REGION_COUNTS;

async function testPage(width, page, heading) {
  const frame = await loadPage(width, page);
  const view = frame.contentWindow;
  const doc = frame.contentDocument;
  const visible = element => element.getClientRects().length > 0;
  check(view.innerWidth === width, "Incorrect viewport width");
  check(doc.querySelector("main h1").textContent.trim() === heading, "Missing page heading");
  check(doc.documentElement.scrollWidth <= width, "Horizontal overflow");

  if (page === "index") {
    check(visible(doc.querySelector("main iframe")), "Missing home video");
  } else if (page === "library-textbooks") {
    check(visible(doc.querySelector('main a[href="library-textbooks-basics.html"]')), "Missing textbook link");
  } else {
    check(visible(doc.querySelector('main a[href$=".pdf"]')), "Missing PDF link");
  }

  await navigateToTextbooks(frame, width);
}

async function testSymbolExplorer(width) {
  const frame = await loadPage(width, "symbol-explorer-groups");

  function hitRegion(left, top, label) {
    const doc = frame.contentDocument;
    const image = doc.querySelector("main img");
    image.scrollIntoView({block: "start"});
    const grid = image.getBoundingClientRect();
    const x = grid.left + (left + 52) * grid.width / 640;
    const y = grid.top + (top + 52) * grid.height / 1067;
    const region = doc.elementFromPoint(x, y);
    check(image.naturalWidth === 640 && image.naturalHeight === 1067, "Grid image did not load");
    check(doc.documentElement.scrollWidth <= width, "Grid overflows viewport");
    check(region?.getAttribute("aria-label") === label, `Incorrect hit target for ${label}`);
    return region;
  }

  const group = hitRegion(0, 0, "Index");
  const groupLoaded = waitForLoad(frame);
  group.click();
  await groupLoaded;
  check(frame.contentWindow.location.pathname.endsWith("/symbol-explorer-group-1.html"), "Group did not open");

  const symbol = hitRegion(106, 212, "Index Hinge on Fist Low");
  const doc = frame.contentDocument;
  const dialog = doc.querySelector("dialog");
  check(dialog && !dialog.open, "Name popup starts open");
  symbol.focus();
  symbol.click();
  check(dialog.open && dialog.textContent.includes("Index Hinge on Fist Low"), "Symbol name did not open");
  const close = dialog.querySelector("button");
  check(doc.activeElement === close, "Popup did not receive focus");
  close.click();
  check(!dialog.open && doc.activeElement === symbol, "Closing popup did not restore focus");
  frame.remove();
}

async function run() {
  for (const width of [320, 1200]) {
    for (const [page, heading] of [
      ["index", "SignWriting"],
      ["library-textbooks", "Textbooks"],
      ["library-textbooks-basics", "SignWriting Basics"]
    ]) {
      try {
        await testPage(width, page, heading);
      } catch (error) {
        throw new Error(`${page} at ${width}px: ${error.message}`);
      }
    }
    try {
      await testSymbolExplorer(width);
    } catch (error) {
      throw new Error(`Symbol explorer at ${width}px: ${error.message}`);
    }
  }
  for (const [page, count] of Object.entries(referenceRegionCounts)) {
    const frame = await loadPage(320, page);
    const regions = frame.contentDocument.querySelectorAll(".symbol-grid .symbol-region");
    check(regions.length === count, `${page} has ${regions.length} regions, expected ${count}`);
    frame.remove();
  }
}

report(run);
</script>
"""

SEARCH_BROWSER_TEST = """
report(async () => {
  for (const width of [320, 1200]) {
    const plain = await loadPage(width, "all-pages", false);
    const page = plain.contentDocument;
    check(page.querySelector(".site-search").hidden, "Search visible without scripts");
    check(page.querySelector('nav a[href="all-pages.html"]').getClientRects().length, "No All pages link");
    check(plain.contentWindow.innerWidth === width, "Incorrect viewport width");
    await navigateToTextbooks(plain, width);

    const frame = await loadPage(width, "library-textbooks");
    const doc = frame.contentDocument;
    const view = frame.contentWindow;
    const search = doc.querySelector('nav [role="search"]');
    const input = search?.querySelector('input[type="search"]');
    check(view.innerWidth === width && input?.getClientRects().length, `No search at ${width}px`);
    const type = query => {
      input.focus();
      input.value = query;
      input.dispatchEvent(new view.Event("input", {bubbles: true}));
    };
    for (const [query, url, title, section, snippet] of [
      ["SignWriting Basics", "library-textbooks-basics.html", "SignWriting Basics", "Library", "brief introduction"],
      ["FAQ", "learning-faq.html", "Frequently Asked Questions", "Learning", "Frequently-asked questions"],
      ["Index on Circle", "symbol-explorer-group-1.html", "Index", "Symbol Explorer", "Index on Circle"]
    ]) {
      type(query);
      const link = search.querySelector("a");
      check(link?.getAttribute("href") === url && link.textContent.includes(title),
        `Expected ${url} first for ${query} at ${width}px`);
      check(link.getClientRects().length && search.textContent.includes(section)
        && search.textContent.includes(snippet), `Missing visible result details for ${query}`);
      check(doc.documentElement.scrollWidth <= width, "Search overflows viewport");
    }
    type("zz-no-such-page");
    check(!search.querySelector("a") && search.textContent.includes("No matching pages"), "Missing empty state");
    type("SignWriting Basics");
    const link = search.querySelector("a");
    link.focus();
    link.dispatchEvent(new view.KeyboardEvent("keydown", {key: "Escape", bubbles: true, cancelable: true}));
    check(doc.activeElement === input && !link.getClientRects().length, "Escape did not close results");
    type("SignWriting Basics");
    check(!view.performance.getEntriesByType("resource").some(entry =>
      ["fetch", "xmlhttprequest"].includes(entry.initiatorType) ||
      new URL(entry.name).protocol !== view.location.protocol ||
      new URL(entry.name).host !== view.location.host
    ), "Search made a fetch or contacted an external server");
    const loaded = waitForLoad(frame);
    search.querySelector("a").click();
    await loaded;
    check(frame.contentWindow.location.pathname.endsWith("/library-textbooks-basics.html"),
      "Search result did not navigate");
    frame.remove();
  }
});
</script>
"""
