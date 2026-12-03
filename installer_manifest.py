"""Generate safe NSIS uninstall instructions for the files in a release stage."""

from __future__ import annotations

import argparse
from pathlib import Path


def _nsis_relative_path(path: Path) -> str:
    value = path.as_posix()
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Percorso non relativo nello stage: {path}")
    if any(character in value for character in ('\x00', '\r', '\n', '"')):
        raise ValueError(f"Nome file non rappresentabile in NSIS: {path}")
    return value.replace("/", "\\").replace("$", "$$")


def render_uninstall_macro(stage_root: Path) -> str:
    root = Path(stage_root).resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)

    packaged_files: list[Path] = []
    packaged_directories: set[Path] = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Lo stage non può contenere collegamenti simbolici: {path}")
        if path.is_file():
            packaged_files.append(path.relative_to(root))
        elif path.is_dir():
            packaged_directories.add(path.relative_to(root))

    if not packaged_files:
        raise ValueError(f"Lo stage non contiene file installabili: {root}")

    lines = ["!macro RemovePackagedFiles"]
    for relative_path in sorted(packaged_files, key=lambda item: item.as_posix().casefold()):
        lines.append(f'Delete "$INSTDIR\\{_nsis_relative_path(relative_path)}"')

    for relative_path in sorted(
        packaged_directories,
        key=lambda item: (-len(item.parts), item.as_posix().casefold()),
    ):
        lines.append(f'RMDir "$INSTDIR\\{_nsis_relative_path(relative_path)}"')
    lines.extend(['RMDir "$INSTDIR"', "!macroend", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    output = Path(arguments.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_uninstall_macro(arguments.stage), encoding="utf-8", newline="\n")
    print(f"Manifest disinstallazione: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
