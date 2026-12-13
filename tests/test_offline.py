"""Exercise offline builds through the command line with local fixtures."""

import os
import subprocess
import sys
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import copyfile
from socket import socket
from socketserver import BaseServer
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import unquote, urljoin, urlsplit

from tests.test_builder import ROOT, PageTags


class FixtureHandler(SimpleHTTPRequestHandler):
    def __init__(
        self, requests: list[str], directory: Path, request: socket,
        client_address: tuple[str, int], server: BaseServer,
    ) -> None:
        self.requests = requests
        super().__init__(request, client_address, server, directory=directory)

    def do_GET(self) -> None:
        self.requests.append(self.path)
        if self.path.startswith("http://"):
            # Proxy requests stay on the local fixture, including same-host archive URLs.
            self.path = urlsplit(self.path).path
        super().do_GET()

    def log_message(self, format: str, *args: object) -> None:
        pass


class OfflineBuildFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "dist"
        self.content = self.root / "content"
        self.content.mkdir()
        assets = self.root / "assets"
        (assets / "static").mkdir(parents=True)
        for name in ("site.css", "symbol-explorer.js", "search.js"):
            copyfile(ROOT / "assets" / name, assets / name)
        (self.content / "nav.yaml").write_text(
            'brand:\n  label: Archive\n  href: index.html\nsections: []\n', encoding="utf-8",
        )
        self.fixtures = self.root / "fixtures"
        self.fixtures.mkdir()
        self.requests: list[str] = []
        handler = partial(FixtureHandler, self.requests, self.fixtures)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.origin = f"http://127.0.0.1:{server.server_port}"

    def page(self, slug: str, markdown: str, extra: str = "") -> None:
        (self.content / f"{slug}.md").write_text(
            f"---\nslug: {slug}\ntitle: {slug}\ndescription: Fixture\nsection: library\n"
            f"{extra}---\n{markdown}\n",
            encoding="utf-8",
        )

    def run_build(self, *options: str, proxy: str | None = None) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PATH": str(self.root / "bin"),
               "no_proxy": "*"}
        if proxy is not None:
            env.update(http_proxy=proxy, no_proxy="127.0.0.1")
        return subprocess.run(
            [sys.executable, "-m", "sw_archive", "build", "--offline", *options],
            cwd=self.root, env=env, check=False, capture_output=True, text=True, timeout=15,
        )

    def build(self, *options: str, proxy: str | None = None) -> subprocess.CompletedProcess[str]:
        result = self.run_build(*options, proxy=proxy)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def destinations(self, page: str, tag: str = "a", attribute: str = "href") -> list[str | None]:
        return [attrs.get(attribute) for name, attrs in PageTags(self.output / page).tags if name == tag]


class OfflineBuildTests(OfflineBuildFixture):
    def test_downloads_direct_files_and_links_to_relative_paths(self) -> None:
        (self.fixtures / "SignWriting Basics.PDF").write_bytes(b"%PDF-fixture")
        (self.fixtures / "lessons.zip").write_bytes(b"PK-fixture")
        pdf = self.origin + "/SignWriting%20Basics.PDF?edition=1"
        self.page("index", f"- [Read]({pdf}#page=2)\n- [Download]({self.origin}/lessons.zip)")
        self.page("library", f"[Shared PDF]({pdf})")

        self.build("--timeout", "2", "--max-workers", "2")

        directory = self.output / "files/library/index"
        self.assertEqual((directory / "SignWriting-Basics.pdf").read_bytes(), b"%PDF-fixture")
        self.assertEqual((directory / "lessons.zip").read_bytes(), b"PK-fixture")
        self.assertIn("files/library/index/SignWriting-Basics.pdf#page=2", self.destinations("index.html"))
        self.assertIn("files/library/index/lessons.zip", self.destinations("index.html"))
        self.assertIn("files/library/index/SignWriting-Basics.pdf", self.destinations("library.html"))
        self.assertEqual(len(list((self.output / "files").rglob("*.pdf"))), 1)
        self.assertCountEqual(self.requests, ["/SignWriting%20Basics.PDF?edition=1", "/lessons.zip"])

        moved = self.root / "moved copy"
        self.output.rename(moved)
        href = "files/library/index/SignWriting-Basics.pdf#page=2"
        resolved = urlsplit(urljoin((moved / "index.html").as_uri(), href))
        self.assertEqual(Path(unquote(resolved.path)).read_bytes(), b"%PDF-fixture")

    def test_distinguishes_files_with_the_same_clean_name(self) -> None:
        (self.fixtures / "Book A.pdf").write_bytes(b"%PDF-first")
        (self.fixtures / "Book-A.pdf").write_bytes(b"%PDF-second")
        self.page("index", f"- [First]({self.origin}/Book%20A.pdf)\n- [Second]({self.origin}/Book-A.pdf)")

        self.build()

        first = "files/library/index/Book-A.pdf"
        second = "files/library/index/Book-A-1.pdf"
        self.assertEqual((self.output / first).read_bytes(), b"%PDF-first")
        self.assertEqual((self.output / second).read_bytes(), b"%PDF-second")
        self.assertIn(first, self.destinations("index.html"))
        self.assertIn(second, self.destinations("index.html"))

    def test_downloads_absolute_direct_files_on_the_archive_host(self) -> None:
        url = "http://m.signwriting.org/book.pdf"
        (self.fixtures / "book.pdf").write_bytes(b"%PDF-archive")
        self.page("index", f"[Read]({url})")

        self.build(proxy=self.origin)

        self.assertEqual(self.requests, [url])
        self.assertIn("files/library/index/book.pdf", self.destinations("index.html"))

    def test_rejects_a_cache_directory_linked_to_the_reference_snapshot(self) -> None:
        self.page("index", f"[Read]({self.origin}/book.pdf)")
        reference = self.root / "work/reference/m_signwriting_org"
        reference.mkdir(parents=True)
        (self.root / "cache-link").symlink_to(reference, target_is_directory=True)

        result = self.run_build("--cache-dir", "cache-link")

        self.assertEqual(result.returncode, 1)
        self.assertIn("reference snapshot", result.stderr)
        self.assertEqual(list(reference.iterdir()), [])
        self.assertEqual(self.requests, [])

    def test_reuses_cached_assets_and_retries_failed_downloads(self) -> None:
        self.page("index", f"- [Read]({self.origin}/book.pdf)\n- [Download]({self.origin}/lessons.zip)")
        (self.fixtures / "book.pdf").write_bytes(b"%PDF-original")

        result = self.build("--cache-dir", "saved-assets")
        self.assertIn("404", result.stderr)
        self.assertNotIn(self.origin + "/lessons.zip", self.destinations("index.html"))
        self.assertFalse((self.output / "files/library/index/lessons.zip").exists())
        self.assertTrue((self.root / "saved-assets").is_dir())
        (self.fixtures / "book.pdf").unlink()
        (self.fixtures / "lessons.zip").write_bytes(b"PK-available")
        self.output = self.root / "new-output"

        result = self.build("--cache-dir", "saved-assets", "--out", str(self.output))

        self.assertEqual(result.stderr, "")
        self.assertEqual((self.output / "files/library/index/book.pdf").read_bytes(), b"%PDF-original")
        self.assertEqual((self.output / "files/library/index/lessons.zip").read_bytes(), b"PK-available")
        self.assertIn("files/library/index/lessons.zip", self.destinations("index.html"))

    def test_dry_run_reports_planned_downloads_without_requesting_or_writing(self) -> None:
        url = self.origin + "/missing.pdf"
        self.page("index", f"- [Read]({url})")

        result = self.build("--dry-run")

        self.assertIn(url, result.stdout)
        self.assertIn("files/library/index/missing.pdf", result.stdout)
        self.assertEqual(result.stderr, "")
        self.assertFalse(self.output.exists())
        self.assertFalse((self.root / ".cache").exists())
        self.assertEqual(self.requests, [])

    def test_youtube_links_and_embed_share_one_cached_video(self) -> None:
        watch = "https://youtu.be/rU-aJQw01C4"
        embed = "https://www.youtube.com/embed/rU-aJQw01C4?rel=0"
        self.page(
            "index", f"- [Watch]({watch})\n- [Start at three seconds]({watch}?t=3s)",
            f'youtube_embed: "{embed}"\n',
        )
        executable = self.root / "bin/yt-dlp"
        executable.parent.mkdir()
        executable.write_text(
            f"#!{sys.executable}\n"
            "from pathlib import Path\n"
            "import sys\n"
            "assert sys.argv[-1] == 'https://www.youtube.com/watch?v=rU-aJQw01C4'\n"
            "with Path('yt-dlp-invocations').open('a') as log:\n"
            "    log.write('download\\n')\n"
            "template = sys.argv[sys.argv.index('--output') + 1]\n"
            "Path(template.replace('%(ext)s', 'mp4')).write_bytes(b'mock video')\n",
            encoding="utf-8",
        )
        executable.chmod(0o700)

        self.build("--include-youtube")

        video = "files/videos/rU-aJQw01C4.mp4"
        self.assertEqual((self.output / video).read_bytes(), b"mock video")
        self.assertIn(video, self.destinations("index.html"))
        self.assertIn(video + "#t=3", self.destinations("index.html"))
        self.assertEqual(self.destinations("index.html", "video", "src"), [video])
        self.assertEqual(self.destinations("index.html", "iframe", "src"), [])
        self.output = self.root / "new-output"

        self.build("--include-youtube", "--out", str(self.output))

        self.assertEqual((self.output / video).read_bytes(), b"mock video")
        self.assertEqual((self.root / "yt-dlp-invocations").read_text(encoding="utf-8"), "download\n")

        executable.unlink()
        result = self.build("--include-youtube", "--out", str(self.output))
        self.assertIn("yt-dlp was not found on PATH", result.stderr)
        self.assertNotIn(watch, self.destinations("index.html"))
        self.assertEqual(self.destinations("index.html", "iframe", "src"), [])

    def test_missing_youtube_downloader_warns_and_removes_remote_destination(self) -> None:
        watch = "https://www.youtube.com/watch?v=rU-aJQw01C4"
        self.page("index", f"[Watch]({watch})")
        skipped = self.build()
        self.assertEqual(skipped.stderr, "")

        result = self.build("--include-youtube")

        self.assertIn("yt-dlp", result.stderr)
        self.assertIn("PATH", result.stderr)
        self.assertNotIn(watch, self.destinations("index.html"))
