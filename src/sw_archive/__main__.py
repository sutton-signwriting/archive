"""Command-line entry point for the SignWriting archive."""

import argparse
from pathlib import Path

from . import REFERENCE_SNAPSHOT
from .builder import build_site
from .importer import import_reference


def main() -> None:
    parser = argparse.ArgumentParser(description="Tools for the SignWriting archive.")
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="Convert the legacy HTML snapshot.")
    importer.add_argument("reference", type=Path, nargs="?", default=REFERENCE_SNAPSHOT)
    importer.add_argument("--out", type=Path, default=Path("."), help="Directory for content/ and assets/.")
    builder = commands.add_parser("build", help="Build the online archive.")
    builder.add_argument("--out", type=Path, default=Path("dist"), help="Directory for the built site.")
    args = parser.parse_args()
    try:
        if args.command == "import":
            count = import_reference(args.reference, args.out)
            print(f"Imported {count} pages.")
        else:
            count = build_site(Path.cwd(), args.out)
            print(f"Built {count} pages in {args.out}.")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
