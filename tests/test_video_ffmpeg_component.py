import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import video_tools
from external_components import MissingComponentError


class VideoFfmpegComponentTests(unittest.TestCase):
    def test_installed_verified_component_sets_imageio_ffmpeg_path(self):
        with TemporaryDirectory() as temporary:
            component_root = Path(temporary)
            executable = component_root / "ffmpeg-n9.1-win64-lgpl" / "bin" / "ffmpeg.exe"
            executable.parent.mkdir(parents=True)
            executable.write_bytes(b"mock executable")
            with patch.dict(os.environ, {"IMAGEIO_FFMPEG_EXE": ""}), \
                 patch("external_components.component_status", return_value="installed"), \
                 patch("external_components.component_path", return_value=component_root):
                result = video_tools.configure_video_ffmpeg()
                self.assertEqual(result, executable)
                self.assertEqual(Path(os.environ["IMAGEIO_FFMPEG_EXE"]), executable)

    def test_frozen_release_explains_how_to_install_missing_ffmpeg(self):
        with patch.dict(os.environ, {"IMAGEIO_FFMPEG_EXE": ""}), \
             patch("external_components.component_status", return_value="missing"), \
             patch("video_tools.shutil.which", return_value=None), \
             patch.object(video_tools.sys, "frozen", True, create=True):
            with self.assertRaises(MissingComponentError) as raised:
                video_tools.configure_video_ffmpeg()
            self.assertEqual(raised.exception.component_id, "ffmpeg-lgpl")
            self.assertIn("scheda", str(raised.exception))

    def test_incomplete_or_corrupt_component_routes_back_to_its_manager_card(self):
        for status in ("installed", "corrupt"):
            with self.subTest(status=status), \
                 patch.dict(os.environ, {"IMAGEIO_FFMPEG_EXE": ""}), \
                 patch("external_components.component_status", return_value=status), \
                 patch("external_components.component_path", return_value=Path("C:/missing-component")):
                with self.assertRaises(MissingComponentError) as raised:
                    video_tools.configure_video_ffmpeg()
                self.assertEqual(raised.exception.component_id, "ffmpeg-lgpl")


if __name__ == "__main__":
    unittest.main()
