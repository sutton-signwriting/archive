"""Plan external asset downloads and publish cached files for offline builds."""

import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from errno import EEXIST, ENOTEMPTY
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path, PurePosixPath
from shutil import copyfile, which
from tempfile import TemporaryDirectory
from typing import Literal
from urllib.parse import SplitResult, parse_qs, unquote, urldefrag, urlsplit
from urllib.request import urlopen

from . import check_reference_output
from .urls import normalize_href

type DownloadStatus = Literal["downloaded", "cached", "failed", "skipped_external"]


DIRECT_EXTENSIONS = {
    ".pdf", ".zip", ".jpg", ".jpeg", ".png", ".gif", ".svg",
    ".mp4", ".mp3", ".doc", ".docx", ".epub",
}


@dataclass(frozen=True)
class OfflineOptions:
    cache_dir: Path = Path(".cache/offline")
    timeout: float = 30
    max_workers: int = 4
    dry_run: bool = False
    include_youtube: bool = False


@dataclass(frozen=True)
class Asset:
    url: str
    path: PurePosixPath
    video: bool = False


def _clean_name(value: str, fallback: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", value).strip(".-_")[:100] or fallback


def _url_key(url: str) -> str:
    return sha256(url.encode("utf-8")).hexdigest()


def _download_file(url: str, target: Path, timeout: float) -> None:
    with urlopen(url, timeout=timeout) as response, target.open("wb") as file:
        expected_length = response.length
        while chunk := response.read(64 * 1024):
            file.write(chunk)
        if expected_length is not None and file.tell() != expected_length:
            raise ValueError("response ended before the declared Content-Length")


def _youtube_id(parsed: SplitResult) -> str | None:
    parts = parsed.path.strip("/").split("/")
    if parsed.hostname == "youtu.be" and len(parts) == 1:
        candidate = parts[0]
    elif parsed.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com",
                              "youtube-nocookie.com", "www.youtube-nocookie.com"}:
        if parts == ["watch"]:
            candidate = parse_qs(parsed.query).get("v", [""])[0]
        elif len(parts) == 2 and parts[0] in {"embed", "shorts", "live", "v"}:
            candidate = parts[1]
        else:
            return None
    else:
        return None
    return candidate if re.fullmatch(r"[a-zA-Z0-9_-]{11}", candidate) else None


def _media_fragment(parsed: SplitResult) -> str:
    query = parse_qs(parsed.query)
    start = query.get("t") or query.get("start") or parse_qs(parsed.fragment).get("t")
    if start:
        value = start[0]
        if re.fullmatch(r"[0-9]+", value):
            return f"t={value}"
        match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", value)
        if match:
            hours, minutes, seconds = (int(part or 0) for part in match.groups())
            return f"t={hours * 3600 + minutes * 60 + seconds}"
    return parsed.fragment


def _download_video(command: str, asset: Asset, staging: Path, timeout: float) -> Path:
    result = subprocess.run(
        [command, "--ignore-config", "--no-playlist", "--socket-timeout", str(timeout),
         "--format", "b[ext=mp4]/b", "--output", str(staging / "asset.%(ext)s"), "--", asset.url],
        check=False, capture_output=True, text=True,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"yt-dlp exited with status {result.returncode}")
    completed = [path for path in staging.glob("asset.*") if re.fullmatch(r"\.[a-zA-Z0-9]+", path.suffix)
                 and path.stem == "asset" and path.is_file() and path.stat().st_size > 0
                 and path.suffix not in {".part", ".ytdl", ".temp"}]
    if len(completed) != 1:
        raise ValueError("yt-dlp did not produce one playable video file")
    return completed[0]


def _cache_entry(
    asset: Asset, cache_entry: Path, command: str | None, options: OfflineOptions,
) -> tuple[Path, DownloadStatus]:
    cached = next((path for path in cache_entry.glob("asset.*") if path.is_file()), None)
    if cached is not None:
        return cached, "cached"

    cache_dir = cache_entry.parent
    cache_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=cache_dir) as staging:
        staging_path = Path(staging)
        if asset.video and command is not None:
            downloaded = _download_video(command, asset, staging_path, options.timeout)
        else:
            downloaded = staging_path / ("asset" + asset.path.suffix)
            _download_file(asset.url, downloaded, options.timeout)
        ready = staging_path / "complete"
        ready.mkdir()
        downloaded.replace(ready / downloaded.name)
        try:
            ready.rename(cache_entry)
        except OSError as error:
            # Another build can publish the same URL while this one downloads it.
            if error.errno not in {EEXIST, ENOTEMPTY}:
                raise
    return next(cache_entry.glob("asset.*")), "downloaded"


class AssetPlan:
    """Track unique asset URLs in page order and resolve published destinations."""

    def __init__(self, include_youtube: bool) -> None:
        self.include_youtube = include_youtube
        self.assets: dict[str, Asset] = {}
        self.paths: set[str] = set()
        self.published: dict[str, str] = {}
        self.skipped_external: set[str] = set()
        self.counts = {"downloaded": 0, "cached": 0, "failed": 0, "skipped_external": 0}

    def _source(self, destination: str) -> tuple[str, SplitResult, str | None]:
        url, _ = urldefrag(normalize_href(destination))
        if url.startswith("//"):
            url = "https:" + url
        parsed = urlsplit(url)
        video = _youtube_id(parsed) if self.include_youtube and parsed.scheme in {"http", "https"} else None
        if video is not None:
            url = f"https://www.youtube.com/watch?v={video}"
        return url, parsed, video

    def collect(self, destination: str, section: str, slug: str) -> None:
        url, parsed, video = self._source(destination)
        if url in self.assets:
            return
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            if parsed.scheme or parsed.netloc:
                self.skipped_external.add(url)
            return
        if video is not None:
            path = self._reserve(PurePosixPath("files/videos"), video, "")
            self.assets[url] = Asset(url, path, video=True)
            return

        filename = PurePosixPath(unquote(parsed.path.rsplit("/", 1)[-1]))
        extension = filename.suffix.lower()
        if extension in DIRECT_EXTENSIONS:
            directory = PurePosixPath("files", _clean_name(section, "archive"), _clean_name(slug, "page"))
            path = self._reserve(directory, _clean_name(filename.stem, "file"), extension)
            self.assets[url] = Asset(url, path)
        else:
            self.skipped_external.add(url)

    def _reserve(self, directory: PurePosixPath, stem: str, extension: str) -> PurePosixPath:
        path = directory / (stem + extension)
        suffix = 1
        while path.as_posix().casefold() in self.paths:
            path = directory / f"{stem}-{suffix}{extension}"
            suffix += 1
        self.paths.add(path.as_posix().casefold())
        return path

    def local_path(self, destination: str) -> str | None:
        url, _, video = self._source(destination)
        if local := self.published.get(url):
            parsed = urlsplit(destination)
            fragment = _media_fragment(parsed) if video is not None else parsed.fragment
            return f"{local}#{fragment}" if fragment else local
        return None

    def describe(self) -> None:
        print(f"Dry run: {len(self.assets)} unique assets")
        for asset in self.assets.values():
            extension = ".<video format>" if asset.video else ""
            print(f"  {asset.url} -> {asset.path}{extension}")

    def download(self, root: Path, output: Path, options: OfflineOptions) -> list[str]:
        cache_dir = root / options.cache_dir
        if self.assets:
            check_reference_output(root, cache_dir)
        command = which("yt-dlp") if self.include_youtube else None
        warnings = []
        if self.include_youtube and command is None:
            warnings.append("yt-dlp was not found on PATH. Skipping YouTube downloads.")

        def publish(asset: Asset) -> tuple[DownloadStatus, str | None, str | None]:
            if asset.video and command is None:
                return "skipped_external", None, None
            cache_entry = cache_dir / _url_key(asset.url)
            check_reference_output(root, cache_entry)
            try:
                cached, status = _cache_entry(asset, cache_entry, command, options)
            except (OSError, HTTPException, ValueError) as error:
                return "failed", None, f"Could not download {asset.url}: {error}"
            local = asset.path.with_suffix(cached.suffix) if asset.video else asset.path
            target = output / local
            check_reference_output(root, target.parent)
            check_reference_output(root, target)
            target.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=target.parent) as staging:
                copied = Path(staging) / target.name
                copyfile(cached, copied)
                copied.replace(target)
            return status, local.as_posix(), None

        self.counts["skipped_external"] = len(self.skipped_external)
        with ThreadPoolExecutor(max_workers=options.max_workers) as workers:
            results = workers.map(publish, self.assets.values())
            for asset, (status, local, warning) in zip(self.assets.values(), results):
                self.counts[status] += 1
                if local is not None:
                    self.published[asset.url] = local
                if warning is not None:
                    warnings.append(warning)
        return warnings
