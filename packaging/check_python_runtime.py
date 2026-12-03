import pathlib
import ssl
import struct
import sys
import tkinter


if sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8:
    raise SystemExit("Serve CPython 3.12 x64.")
if tkinter.TclVersion != 8.6 or tkinter.TkVersion != 8.6:
    raise SystemExit("Serve Tcl/Tk 8.6: TkDnD non funziona con Tcl/Tk 9.")
ssl_source = pathlib.Path(ssl.__file__).read_text(encoding="utf-8", errors="replace")
if "codex-rejected-cas.pem" in ssl_source:
    raise SystemExit("Usa un'installazione CPython standard: il runtime SSL Codex non è distribuibile.")
