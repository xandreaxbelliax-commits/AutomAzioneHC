"""Small filters for the Windows release bundle."""

from __future__ import annotations

from pathlib import PureWindowsPath
from typing import Iterable, TypeVar


T = TypeVar("T")


def filter_release_binaries(binaries: Iterable[T]) -> list[T]:
    """Omit unused or host-specific binaries from the Windows release bundle."""
    return [
        entry
        for entry in binaries
        if not _is_excluded_release_binary(entry)
    ]


def _is_excluded_release_binary(entry: T) -> bool:
    destination = PureWindowsPath(str(entry[0])).name.casefold()
    if destination.startswith("opencv_videoio_ffmpeg"):
        # Video uses the separately managed FFmpeg component, not OpenCV's LGPL plugin.
        return True

    # PyInstaller can resolve Pillow's AVIF runtime imports from Codex's private PATH.
    # Those host files are not release inputs: Windows resolves API-set contracts itself,
    # and the release installer must provide/check the official VC runtime prerequisite.
    source = str(entry[1]).replace("\\", "/").casefold()
    return "/windowsapps/openai.codexprimaryruntime." in source
