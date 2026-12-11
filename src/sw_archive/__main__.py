"""Command-line entry point for the SignWriting archive."""

import argparse
from pathlib import Path

from .importer import import_reference


def main() -> None:
    parser = argparse.ArgumentParser(description="Tools for the SignWriting archive.")
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="Convert the legacy HTML snapshot.")
    importer.add_argument("reference", type=Path, nargs="?", default=Path("work/reference/m_signwriting_org"))
    importer.add_argument("--out", type=Path, default=Path("."), help="Directory for content/ and assets/.")
    args = parser.parse_args()
    try:
        count = import_reference(args.reference, args.out)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(f"Imported {count} pages.")


if __name__ == "__main__":
    main()
