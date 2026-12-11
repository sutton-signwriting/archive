"""Exercise offline builds through the command line with local fixtures."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from tests.test_builder import ROOT, PageTags


class FixtureHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


class OfflineBuildTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "dist"
        self.content = self.root / "content"
        self.content.mkdir()
        assets = self.root / "assets"
        (assets / "static").mkdir(parents=True)
        for name in ("site.css", "site.js", "symbol-explorer.js", "search.js"):
            copyfile(ROOT / "assets" / name, assets / name)
        (self.content / "nav.yaml").write_text(
            'brand:\n  label: Archive\n  href: index.html\nsections: []\n', encoding="utf-8",
        )
        self.fixtures = self.root / "fixtures"
        self.fixtures.mkdir()
        handler = partial(FixtureHandler, directory=self.fixtures)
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

    def build(self, *options: str) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [sys.executable, "-m", "sw_archive", "build", "--offline", *options],
            cwd=self.root,
            env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "PATH": str(self.root / "bin"),
                 "no_proxy": "*"},
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def destinations(self, page: str, tag: str = "a", attribute: str = "href") -> list[str | None]:
        return [attrs.get(attribute) for name, attrs in PageTags(self.output / page).tags if name == tag]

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

    def test_reuses_cached_assets_and_retries_failed_downloads(self) -> None:
        self.page("index", f"- [Read]({self.origin}/book.pdf)\n- [Download]({self.origin}/lessons.zip)")
        (self.fixtures / "book.pdf").write_bytes(b"%PDF-original")

        result = self.build("--cache-dir", "saved-assets")
        self.assertIn("404", result.stderr)
        self.assertIn(self.origin + "/lessons.zip", self.destinations("index.html"))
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

    def test_youtube_links_and_embed_share_one_cached_video(self) -> None:
        watch = "https://youtu.be/rU-aJQw01C4"
        embed = "https://www.youtube.com/embed/rU-aJQw01C4?rel=0"
        self.page("index", f"- [Watch]({watch})", f'youtube_embed: "{embed}"\n')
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
        self.assertEqual(self.destinations("index.html", "video", "src"), [video])
        self.assertEqual(self.destinations("index.html", "iframe", "src"), [])
        self.output = self.root / "new-output"

        self.build("--include-youtube", "--out", str(self.output))

        self.assertEqual((self.output / video).read_bytes(), b"mock video")
        self.assertEqual((self.root / "yt-dlp-invocations").read_text(encoding="utf-8"), "download\n")

    def test_missing_youtube_downloader_warns_and_leaves_remote_destination(self) -> None:
        watch = "https://www.youtube.com/watch?v=rU-aJQw01C4"
        self.page("index", f"[Watch]({watch})")
        skipped = self.build()
        self.assertEqual(skipped.stderr, "")

        result = self.build("--include-youtube")

        self.assertIn("yt-dlp", result.stderr)
        self.assertIn("PATH", result.stderr)
        self.assertIn(watch, self.destinations("index.html"))
