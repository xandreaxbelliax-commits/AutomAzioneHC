"""File extensions for current and legacy native projects."""

from pathlib import Path


PROJECT_EXTENSION = '.aahc'
LEGACY_PROJECT_EXTENSION = '.scontorno'
SUPPORTED_PROJECT_EXTENSIONS = frozenset((PROJECT_EXTENSION, LEGACY_PROJECT_EXTENSION))


def is_project_file(path):
    return Path(path).suffix.casefold() in SUPPORTED_PROJECT_EXTENSIONS
