import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from release_info import read_app_version


class ReleaseInfoTests(unittest.TestCase):
    def test_reads_trimmed_version_from_release_data(self):
        with TemporaryDirectory() as temp:
            Path(temp, "VERSION.txt").write_text(" 0.1.8\n", encoding="utf-8")
            self.assertEqual(read_app_version(temp), "0.1.8")

    def test_missing_version_file_has_clear_development_fallback(self):
        with TemporaryDirectory() as temp:
            self.assertEqual(read_app_version(temp), "Versione di sviluppo")


if __name__ == "__main__":
    unittest.main()
