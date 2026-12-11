"""Command-line entry point for the SignWriting archive."""

import argparse
from pathlib import Path

from . import REFERENCE_SNAPSHOT
from .builder import build_site
from .importer import import_reference
from .offline import OfflineOptions


def main() -> None:
    parser = argparse.ArgumentParser(description="Tools for the SignWriting archive.")
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="Convert the legacy HTML snapshot.")
    importer.add_argument("reference", type=Path, nargs="?", default=REFERENCE_SNAPSHOT)
    importer.add_argument("--out", type=Path, default=Path("."), help="Directory for content/ and assets/.")
    builder = commands.add_parser("build", help="Build the archive.")
    builder.add_argument("--out", type=Path, default=Path("dist"), help="Directory for the built site.")
    builder.add_argument("--offline", action="store_true", help="Download and link to local assets.")
    builder.add_argument("--cache-dir", type=Path, default=OfflineOptions.cache_dir)
    builder.add_argument("--timeout", type=float, default=OfflineOptions.timeout, metavar="SECONDS")
    builder.add_argument("--max-workers", type=int, default=OfflineOptions.max_workers)
    builder.add_argument("--include-youtube", action="store_true", help="Download linked YouTube videos with yt-dlp.")
    builder.add_argument("--dry-run", action="store_true", help="Print the offline download plan without writing files.")
    args = parser.parse_args()
    try:
        if args.command == "import":
            count = import_reference(args.reference, args.out)
            print(f"Imported {count} pages.")
        else:
            offline = None
            if args.offline:
                if not 0 < args.timeout < float("inf") or args.max_workers < 1:
                    builder.error("--timeout and --max-workers must be positive and finite")
                offline = OfflineOptions(
                    cache_dir=args.cache_dir, timeout=args.timeout, max_workers=args.max_workers,
                    dry_run=args.dry_run, include_youtube=args.include_youtube,
                )
            elif args.dry_run:
                builder.error("--dry-run requires --offline")
            count = build_site(Path.cwd(), args.out, offline=offline)
            if not args.dry_run:
                print(f"Built {count} pages in {args.out}.")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
