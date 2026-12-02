import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app_paths import app_data_dir, cache_dir, model_dir, user_config_path


class AppPathsTests(unittest.TestCase):
    def test_user_data_dir_honors_release_override(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "aahc-data"
            environment = {
                "AUTOMAZIONEHC_DATA_DIR": str(root),
                "LOCALAPPDATA": str(Path(temp) / "windows-local"),
            }
            with patch.dict(os.environ, environment, clear=True):
                self.assertEqual(app_data_dir(), root)
                self.assertEqual(model_dir(), root / "models")
                self.assertEqual(cache_dir(), root / "cache")

    def test_user_data_dir_uses_per_user_local_app_data(self):
        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp) / "Local"
            environment = {"LOCALAPPDATA": str(local)}
            with patch.dict(os.environ, environment, clear=True):
                self.assertEqual(app_data_dir(), local / "AutomAzioneHC")

    def test_user_data_dir_falls_back_to_xdg_data_home(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp) / "data"
            with patch.dict(os.environ, {"XDG_DATA_HOME": str(data)}, clear=True):
                self.assertEqual(app_data_dir(), data / "AutomAzioneHC")

    def test_user_config_path_migrates_legacy_file_once(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "user-data"
            legacy = Path(temp) / "legacy.json"
            legacy.write_text('{"saved": true}', encoding="utf-8")
            with patch.dict(os.environ, {"AUTOMAZIONEHC_DATA_DIR": str(root)}, clear=True):
                first = user_config_path("preferences.json", legacy_path=legacy)
                self.assertEqual(first.read_text(encoding="utf-8"), '{"saved": true}')
                self.assertEqual(legacy.read_text(encoding="utf-8"), '{"saved": true}')
                first.write_text('{"saved": false}', encoding="utf-8")
                second = user_config_path("preferences.json", legacy_path=legacy)
                self.assertEqual(second.read_text(encoding="utf-8"), '{"saved": false}')
                self.assertEqual(legacy.read_text(encoding="utf-8"), '{"saved": true}')

    def test_user_config_path_rejects_directory_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"AUTOMAZIONEHC_DATA_DIR": temp}, clear=True):
                with self.assertRaisesRegex(ValueError, "nome file"):
                    user_config_path("../escape.json")


if __name__ == "__main__":
    unittest.main()
