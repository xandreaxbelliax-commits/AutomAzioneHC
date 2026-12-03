"""Read version metadata bundled with the release build."""

from pathlib import Path


def read_app_version(root: str | Path) -> str:
    try:
        version = (Path(root) / "VERSION.txt").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        version = ""
    return version or "Versione di sviluppo"
