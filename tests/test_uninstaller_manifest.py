from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from installer_manifest import render_uninstall_macro


class UninstallerManifestTests(unittest.TestCase):
    def test_removes_only_packaged_files_and_only_empty_directories(self):
        with TemporaryDirectory() as temporary_directory:
            stage = Path(temporary_directory) / "stage"
            (stage / "assets").mkdir(parents=True)
            (stage / "_internal" / "nested").mkdir(parents=True)
            (stage / "assets" / "logo.ico").write_bytes(b"logo")
            (stage / "_internal" / "nested" / "$runtime.dll").write_bytes(b"dll")

            macro = render_uninstall_macro(stage)

        self.assertIn('Delete "$INSTDIR\\assets\\logo.ico"', macro)
        self.assertIn('Delete "$INSTDIR\\_internal\\nested\\$$runtime.dll"', macro)
        self.assertNotIn("RMDir /r", macro)
        self.assertLess(
            macro.index('RMDir "$INSTDIR\\_internal\\nested"'),
            macro.index('RMDir "$INSTDIR\\_internal"'),
        )
        self.assertTrue(macro.rstrip().endswith('RMDir "$INSTDIR"\n!macroend'))

    def test_rejects_missing_stage(self):
        with TemporaryDirectory() as temporary_directory:
            missing = Path(temporary_directory) / "missing"
            with self.assertRaises(FileNotFoundError):
                render_uninstall_macro(missing)


if __name__ == "__main__":
    unittest.main()
