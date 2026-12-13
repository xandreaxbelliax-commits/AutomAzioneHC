from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ReleaseRegistrationIdentityTests(unittest.TestCase):
    def test_release_does_not_reuse_the_working_copy_prog_id_or_thumbnail_clsid(self):
        source = (ROOT / "shell_preview" / "RegistrationHelper.cs").read_text(encoding="utf-8")

        prog_id = re.search(r'const string ReleaseProgId = "([^"]+)";', source)
        class_id = re.search(r'const string ReleaseClassId = "([^"]+)";', source)

        self.assertIsNotNone(prog_id)
        self.assertIsNotNone(class_id)
        self.assertEqual(prog_id.group(1), "AutomAzioneHC.Release.Project")
        self.assertNotEqual(prog_id.group(1), "AutomAzioneHC.Project")
        self.assertNotEqual(class_id.group(1), "{0F4F5659-D383-4945-A534-01E1EED1D23F}")

    def test_conflicting_shared_thumbnail_registration_is_left_untouched(self):
        source = (ROOT / "shell_preview" / "RegistrationHelper.cs").read_text(encoding="utf-8")

        self.assertIn("SelectInstallWrites", source)
        self.assertIn("IsSharedPreviewWrite", source)
        self.assertIn("HasConflictingValue", source)

    def test_release_registers_an_image_open_with_handler_and_thumbnail_badge(self):
        source = (ROOT / "shell_preview" / "RegistrationHelper.cs").read_text(encoding="utf-8")

        self.assertIn('const string ReleaseApplicationPath = @"Software\\Classes\\Applications\\AutomAzioneHC.exe";', source)
        self.assertIn('new RegistryWrite(ReleaseApplicationPath, "TypeOverlay", overlay)', source)
        self.assertIn('".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".ico", ".avif"', source)
        self.assertIn('ReleaseApplicationPath + @"\\SupportedTypes\\" + extension', source)
        self.assertIn("AddMissingSharedRegistrations", source)

    def test_uninstaller_compares_the_registered_path_with_its_install_directory(self):
        source = (ROOT / "packaging" / "AutomAzioneHC.nsi").read_text(encoding="utf-8")

        self.assertIn('GetFullPathName $1 "$INSTDIR"', source)
        self.assertIn('StrCmp $0 "$1" un_valid_install_path', source)
        self.assertNotIn('StrCmp $0 "$EXEDIR"', source)

    def test_registry_cleanup_tracks_created_parent_keys(self):
        source = (ROOT / "shell_preview" / "RegistrationHelper.cs").read_text(encoding="utf-8")

        self.assertIn("path.LastIndexOf('\\\\')", source)
        self.assertIn("keys.Add(path)", source)


if __name__ == "__main__":
    unittest.main()
