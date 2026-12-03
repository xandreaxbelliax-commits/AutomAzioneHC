"""Do not collect the GPL-enabled ffmpeg.exe shipped inside imageio-ffmpeg."""

from PyInstaller.utils.hooks import collect_data_files


datas = collect_data_files("imageio_ffmpeg", excludes=["binaries/*", "binaries/**"])
