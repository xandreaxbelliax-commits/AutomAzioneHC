"""Refresh Explorer only after the final, closed project replaces its target."""
import ctypes
import logging
import os
from pathlib import Path
import subprocess

def notify_project_saved(path,created=False):
    if os.name!='nt':return
    destination=Path(path).resolve()
    try:
        notify=ctypes.windll.shell32.SHChangeNotify
        notify.argtypes=[ctypes.c_long,ctypes.c_uint,ctypes.c_wchar_p,ctypes.c_void_p]
        notify.restype=None
        # PATHW + FLUSHNOWAIT: queue both events without blocking the save worker.
        notify(0x2 if created else 0x2000,0x2005,str(destination),None)
        notify(0x1000,0x2005,str(destination.parent),None)
        helper=Path(__file__).parent/'shell_preview'/'Refresh-Thumbnail.exe'
        if helper.is_file():
            subprocess.Popen([str(helper),str(destination)],stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                             creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError,AttributeError):
        # A thumbnail failure must never turn a completed save into an error.
        logging.getLogger(__name__).debug('Anteprima Explorer non aggiornata',exc_info=True)
