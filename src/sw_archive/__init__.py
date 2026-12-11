"""Tools for the SignWriting archive."""

from pathlib import Path

REFERENCE_SNAPSHOT = Path("work/reference/m_signwriting_org")


def check_reference_output(root: Path, target: Path) -> None:
    """Reject writes into the read-only reference snapshot."""
    if target.resolve().is_relative_to((root / REFERENCE_SNAPSHOT).resolve()):
        raise ValueError(f"Output would overwrite the reference snapshot: {target}")
