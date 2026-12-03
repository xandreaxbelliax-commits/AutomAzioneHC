from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class VCRedistInstallerTests(unittest.TestCase):
    def test_installer_embeds_official_redist_and_checks_it_before_registry_setup(self):
        source = (ROOT / "packaging" / "AutomAzioneHC.nsi").read_text(encoding="utf-8")

        self.assertIn('!ifndef VC_REDIST_FILE', source)
        self.assertIn('File /oname=$PLUGINSDIR\\vc_redist.x64.exe "${VC_REDIST_FILE}"', source)
        runtime_call = source.index("/install-vc-runtime")
        registry_call = source.index('RegistrationHelper.exe" /install "$INSTDIR"')
        self.assertLess(runtime_call, registry_call)
        self.assertIn("UAC", source[runtime_call:registry_call])

    def test_runtime_helper_checks_version_and_waits_for_elevated_redist(self):
        source = (ROOT / "shell_preview" / "RegistrationHelper.cs").read_text(encoding="utf-8")

        self.assertIn("/install-vc-runtime", source)
        self.assertIn("RegistryView.Registry64", source)
        self.assertIn('Verb = "runas"', source)
        self.assertIn("WaitForExit()", source)

    def test_build_pins_and_validates_the_official_redist(self):
        source = (ROOT / "packaging" / "build-release.ps1").read_text(encoding="utf-8")

        self.assertIn("9C02C9ED120F671B900E6B9471D890E3B2414117A7E53F4AE2E855466FA2B7C9", source)
        self.assertIn("Get-AuthenticodeSignature", source)
        self.assertIn("/DVC_REDIST_FILE=", source)


if __name__ == "__main__":
    unittest.main()
