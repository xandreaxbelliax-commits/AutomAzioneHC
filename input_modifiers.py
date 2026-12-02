"""Tk modifier masks differ between native Windows, macOS and X11."""
import sys

# Windows uses Mod1 (0x8) for Num Lock, not Alt. Treating both bits as
# Alt makes every unmodified mouse click add to the current selection.
ALT_MASK = 0x20000 if sys.platform == 'win32' else 0x10 if sys.platform == 'darwin' else 0x8
