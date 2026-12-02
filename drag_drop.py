"""Optional Tk drag-and-drop support for opening local files.

Install ``tkinterdnd2`` to enable native Windows file drops. The editor can
still start normally when that optional package is absent.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from typing import Callable, Iterable


def create_root() -> tk.Tk:
    """Create a Tk root with DnD support when tkinterdnd2 is installed."""
    try:
        from tkinterdnd2 import TkinterDnD
        root = TkinterDnD.Tk()
    except (ImportError, tk.TclError, RuntimeError):
        root = tk.Tk()
        root._scontorno_dnd_available = False
        return root
    root._scontorno_dnd_available = True
    return root


def parse_drop_data(widget: tk.Misc, data: str) -> list[str]:
    """Decode TkDND's Tcl list representation and keep existing file paths."""
    try:
        values = widget.tk.splitlist(data)
    except (tk.TclError, TypeError):
        return []
    paths: list[str] = []
    for value in values:
        try:
            path = Path(str(value)).expanduser()
            if path.is_file():
                paths.append(str(path))
        except (OSError, ValueError, TypeError):
            continue
    return paths


def install_drop_target(widget: tk.Misc, callback: Callable[[list[str]], object]) -> bool:
    """Register a widget to receive file drops; return whether it succeeded.

    ``callback`` receives the existing dropped paths as a list. Register the
    root and the main image canvas separately so drops work over both the
    window background and the editor surface.
    """
    try:
        from tkinterdnd2 import COPY, DND_FILES, REFUSE_DROP

        widget.drop_target_register(DND_FILES)

        def on_drop(event: object) -> str:
            data = getattr(event, 'data', '')
            paths = parse_drop_data(widget, data)
            if not paths:
                return REFUSE_DROP
            accepted = callback(paths)
            return REFUSE_DROP if accepted is False else COPY

        widget.dnd_bind('<<Drop>>', on_drop)
        return True
    except (ImportError, AttributeError, tk.TclError):
        return False


def install_drop_targets(widgets: Iterable[tk.Misc], callback: Callable[[list[str]], object]) -> int:
    """Register multiple widgets and return the number of successful targets."""
    return sum(1 for widget in widgets if install_drop_target(widget, callback))
