# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

RELEASE_ROOT = Path(SPECPATH).resolve().parent
sys.path.insert(0, str(RELEASE_ROOT))

from PyInstaller.utils.hooks import collect_data_files, collect_submodules
from release_packaging import filter_release_binaries


ICON = RELEASE_ROOT / "assets" / "automazionehc.ico"

datas = [
    (str(RELEASE_ROOT / "assets"), "assets"),
    (str(RELEASE_ROOT / "GUIDA.md"), "."),
    (str(RELEASE_ROOT / "README.md"), "."),
    (str(RELEASE_ROOT / "VERSION.txt"), "."),
    (str(RELEASE_ROOT / "SOSTIENI.md"), "."),
    (str(RELEASE_ROOT / "packaging" / "paypal-support-qr-padded.bmp"), "assets"),
    (str(RELEASE_ROOT / "LICENSE"), "."),
    (str(RELEASE_ROOT / "THIRD_PARTY_COMPONENTS.md"), "."),
    (str(RELEASE_ROOT / "THIRD_PARTY_NOTICES.md"), "."),
    (str(RELEASE_ROOT / "shell_preview" / "Refresh-Thumbnail.exe"), "shell_preview"),
    (str(RELEASE_ROOT / "shell_preview" / "RegistrationHelper.exe"), "shell_preview"),
    (str(RELEASE_ROOT / "shell_preview" / "native" / "arcthumb.dll"), "shell_preview/native"),
    (str(RELEASE_ROOT / "shell_preview" / "native" / "NOTICE.md"), "shell_preview/native"),
    (str(RELEASE_ROOT / "shell_preview" / "native" / "RUST-THIRD-PARTY-NOTICES.md"), "shell_preview/native"),
    (str(RELEASE_ROOT / "shell_preview" / "native" / "LICENSE-MIT"), "shell_preview/native"),
    (str(RELEASE_ROOT / "shell_preview" / "native" / "LICENSE-APACHE"), "shell_preview/native"),
]
datas += collect_data_files("tkinterdnd2")

hiddenimports = ["cv2", "onnxruntime.capi.onnxruntime_pybind11_state"]
hiddenimports += collect_submodules("spandrel")
hiddenimports += collect_submodules("tkinterdnd2")

a = Analysis(
    [str(RELEASE_ROOT / "app.py")],
    pathex=[str(RELEASE_ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[str(RELEASE_ROOT / "packaging" / "hooks")],
    hooksconfig={},
    excludes=["pytest", "tests"],
    noarchive=False,
    optimize=1,
)
a.binaries = filter_release_binaries(a.binaries)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AutomAzioneHC",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ICON),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AutomAzioneHC",
)
