from pathlib import Path
import unittest
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]


class InstallerDonationPromptTests(unittest.TestCase):
    def test_padded_qr_extends_white_top_margin_without_squashing_the_qr(self):
        original = Image.open(ROOT / "packaging" / "paypal-support-qr.bmp").convert("RGB")
        padded = Image.open(ROOT / "packaging" / "paypal-support-qr-padded.bmp").convert("RGB")

        self.assertEqual(original.size, (500, 500))
        self.assertEqual(padded.size, (500, 522))
        self.assertEqual(padded.crop((0, 22, 500, 522)).tobytes(), original.tobytes())
        self.assertEqual(padded.crop((0, 0, 500, 22)).getextrema(), ((255, 255), (255, 255), (255, 255)))

    def test_nsis_declares_utf8_for_italian_copy(self):
        script = (ROOT / "packaging" / "AutomAzioneHC.nsi").read_text(encoding="utf-8")

        self.assertIn("# -*- coding: utf-8 -*-", script.splitlines()[:2])

    def test_optional_donation_page_precedes_installation_pages(self):
        script = (ROOT / "packaging" / "AutomAzioneHC.nsi").read_text(encoding="utf-8")
        script += "\n" + (ROOT / "packaging" / "installer-localization.nsh").read_text(encoding="utf-8")
        license_file = (ROOT / "LICENSE").read_text(encoding="utf-8")
        spec = (ROOT / "packaging" / "AutomAzioneHC.spec").read_text(encoding="utf-8")
        readable_copy = " ".join(script.replace("$\\r$\\n", " ").casefold().split())
        donation_page = script.index("Page custom DonationPageShow DonationPageLeave")
        license_page = script.index('!insertmacro MUI_PAGE_LICENSE "${STAGE_DIR}\\_internal\\LICENSE"')
        directory_page = script.index("!insertmacro MUI_PAGE_DIRECTORY")
        install_page = script.index("!insertmacro MUI_PAGE_INSTFILES")

        self.assertLess(donation_page, directory_page)
        self.assertLess(donation_page, license_page)
        self.assertLess(license_page, directory_page)
        self.assertLess(donation_page, install_page)
        self.assertIn("premi avanti per continuare senza donare", readable_copy)
        self.assertIn('!define MUI_PAGE_HEADER_TEXT "GPL-3.0-or-later"', script)
        self.assertIn('!insertmacro MUI_PAGE_LICENSE "${STAGE_DIR}\\_internal\\LICENSE"', script)
        self.assertIn("GPL-3.0-or-later", license_file)
        self.assertIn('(str(RELEASE_ROOT / "LICENSE"), ".")', spec)

    def test_qr_and_clickable_paypal_link_are_embedded_in_setup(self):
        script = (ROOT / "packaging" / "AutomAzioneHC.nsi").read_text(encoding="utf-8")
        build = (ROOT / "packaging" / "build-release.ps1").read_text(encoding="utf-8")
        donation_page = (ROOT / "SOSTIENI.md").read_text(encoding="utf-8")
        spec = (ROOT / "packaging" / "AutomAzioneHC.spec").read_text(encoding="utf-8")

        self.assertTrue((ROOT / "packaging" / "paypal-support-qr-padded.bmp").is_file())
        self.assertIn('File /oname=$PLUGINSDIR\\paypal-support-qr.bmp "${QR_IMAGE}"', script)
        self.assertIn("${NSD_SetStretchedBitmap}", script)
        self.assertIn('nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}|${SS_NOTIFY}" 0x0 174u 108u 110u 12u "paypal.me/6Sh6in6"', script)
        self.assertIn('ExecShell "open" "https://paypal.me/6Sh6in6"', script)
        self.assertIn("/DQR_IMAGE=$qrImage", build)
        self.assertIn("https://paypal.me/6Sh6in6", donation_page)
        self.assertIn('(str(RELEASE_ROOT / "SOSTIENI.md"), ".")', spec)

    def test_donation_page_has_full_centered_punk_copy_and_visible_link(self):
        script = (ROOT / "packaging" / "AutomAzioneHC.nsi").read_text(encoding="utf-8")
        localized_strings = (ROOT / "packaging" / "installer-localization.nsh").read_text(encoding="utf-8")
        script += "\n" + localized_strings
        readable_copy = " ".join(script.replace("$\\r$\\n", " ").casefold().split())

        self.assertIn('"Il programma è gratis e open source. Il caffè, purtroppo, no."', script)
        self.assertIn("mouse in sciopero", readable_copy)
        self.assertIn("anche 2 spicci fanno la differenza", readable_copy)
        self.assertIn("Grazie per la collaborazione e goditi il programma", script)
        self.assertIn("premi avanti per continuare senza donare", readable_copy)
        self.assertIn('"${DEFAULT_STYLES}|${SS_CENTER}|${SS_NOTIFY}"', script)
        self.assertIn('CreateFont $DonationHeadingFont "Segoe UI" 11 700', script)
        self.assertIn('SetCtlColors $DonationHeading "800080" "transparent"', script)
        self.assertIn('CreateFont $DonationBodyFont "Segoe UI" 9 700', script)
        self.assertIn('SetCtlColors $DonationBody "1E5AA8" "transparent"', script)
        self.assertIn('CreateFont $DonationLinkFont "Segoe UI" 9 700 /UNDERLINE', script)
        self.assertIn('SetCtlColors $DonationLink "1E5AA8" "transparent"', script)
        self.assertIn('SetCtlColors $DonationFooter "1E5AA8" "transparent"', script)
        self.assertRegex(script, r'\$\{NSD_SetStretchedBitmap\} \$DonationQrControl "\$PLUGINSDIR\\paypal-support-qr\.bmp" \$DonationQrHandle')
        self.assertIn('182u 14u 92u 96u', script)
        self.assertIn('LangString DONATION_FOOTER ${LANG_Italian} "Grazie per la collaborazione e goditi il programma."', script)

    def test_bengali_and_urdu_installer_copy_follows_the_selected_app_language(self):
        script = (ROOT / "packaging" / "AutomAzioneHC.nsi").read_text(encoding="utf-8")
        self.assertIn('StrCmp $AppLanguageCode "bn" installer_text_bn', script)
        self.assertIn('StrCmp $AppLanguageCode "ur" installer_text_ur', script)
        self.assertIn('StrCpy $DonationHeadingText "প্রোগ্রামটি বিনামূল্যে ও ওপেন সোর্স। কফি, দুর্ভাগ্যবশত, নয়।"', script)
        self.assertIn('StrCpy $DonationHeadingText "یہ پروگرام مفت اور اوپن سورس ہے۔ افسوس، کافی نہیں۔"', script)
        self.assertIn('StrCpy $DesktopShortcutLabelText "ডেস্কটপ শর্টকাট তৈরি করুন"', script)
        self.assertIn('StrCpy $DesktopShortcutLabelText "ڈیسک ٹاپ شارٹ کٹ بنائیں"', script)


if __name__ == "__main__":
    unittest.main()
