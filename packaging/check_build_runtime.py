import pathlib
import ssl
import struct
import sys
import tkinter

from tkinterdnd2 import TkinterDnD


if sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8:
    raise SystemExit("Serve Python 3.12 x64.")
if tkinter.TclVersion != 8.6 or tkinter.TkVersion != 8.6:
    raise SystemExit("Serve Tcl/Tk 8.6: TkDnD non funziona con Tcl/Tk 9.")
ssl_source = pathlib.Path(ssl.__file__).read_text(encoding="utf-8", errors="replace")
if "codex-rejected-cas.pem" in ssl_source:
    raise SystemExit("Il modulo ssl contiene una dipendenza privata del runtime Codex.")

root = TkinterDnD.Tk()
try:
    root.tk.call("package", "require", "tkdnd")
finally:
    root.destroy()
