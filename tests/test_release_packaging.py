from pathlib import Path
import unittest

from release_packaging import filter_release_binaries


class ReleasePackagingTests(unittest.TestCase):
    def test_pyinstaller_spec_uses_no_private_codex_ssl_hook(self):
        spec = (Path(__file__).resolve().parents[1] / "packaging" / "AutomAzioneHC.spec").read_text(encoding="utf-8")

        self.assertNotIn("codex-rejected-cas.pem", spec)
        self.assertNotIn("ssl_resource_hook.py", spec)
        self.assertIn('"VERSION.txt"', spec)

    def test_excludes_opencv_videoio_ffmpeg_plugin_only(self):
        binaries = [
            (r"cv2\opencv_videoio_ffmpeg500_64.dll", "C:/wheel/ffmpeg.dll", "BINARY"),
            (r"cv2\cv2.pyd", "C:/wheel/cv2.pyd", "EXTENSION"),
            (r"torch\lib\torch_cpu.dll", "C:/wheel/torch_cpu.dll", "BINARY"),
            (r"nested\OpenCV_VideoIO_FFmpeg.dll", "C:/wheel/other.dll", "BINARY"),
        ]

        self.assertEqual(
            [entry[0] for entry in filter_release_binaries(binaries)],
            [r"cv2\cv2.pyd", r"torch\lib\torch_cpu.dll"],
        )

    def test_excludes_native_dlls_resolved_from_codex_build_environment(self):
        codex_runtime = (
            r"C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_"
            r"26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\libheif\libheif\bin"
        )
        binaries = [
            ("api-ms-win-crt-runtime-l1-1-0.dll", codex_runtime + r"\api-ms-win-crt-runtime-l1-1-0.dll", "BINARY"),
            ("vcruntime140.dll", r"C:\Windows\System32\vcruntime140.dll", "BINARY"),
            ("PIL\\_avif.cp312-win_amd64.pyd", r"C:\release\.venv-release-312\Lib\site-packages\PIL\_avif.cp312-win_amd64.pyd", "EXTENSION"),
        ]

        self.assertEqual(
            [entry[0] for entry in filter_release_binaries(binaries)],
            ["vcruntime140.dll", "PIL\\_avif.cp312-win_amd64.pyd"],
        )


if __name__ == "__main__":
    unittest.main()
