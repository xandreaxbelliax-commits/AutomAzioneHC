import hashlib
import io
import threading
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import external_components


class _Response(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


class ExternalComponentsTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = b"verified model bytes"
        self.spec = replace(
            external_components.COMPONENTS["inspyrenet"],
            sha256=hashlib.sha256(self.data).hexdigest(),
            expected_size=len(self.data),
        )
        self.catalog = dict(external_components.COMPONENTS)
        self.catalog["inspyrenet"] = self.spec

    def test_component_paths_are_confined_to_model_root(self):
        path = external_components.component_path("inspyrenet", self.root)
        self.assertEqual(path, self.root / "inspyrenet" / "inspyrenet_base.onnx")

    def test_upscaler_weights_are_pinned_safe_files_under_user_model_root(self):
        expected = {
            "upscale-hfa2k-span": ("2xHFA2kSPAN.safetensors", 8_903_384),
            "upscale-lexica-dat2": ("4xLexicaDAT2_otf.safetensors", 139_792_588),
            "upscale-realwebphoto-atd": ("4xRealWebPhoto_v3_atd.safetensors", 81_689_540),
        }
        for component_id, (filename, size) in expected.items():
            with self.subTest(component=component_id):
                spec = external_components.get_component(component_id)
                self.assertEqual(external_components.component_path(component_id, self.root), self.root / "upscale" / filename)
                self.assertEqual(spec.expected_size, size)
                self.assertEqual(len(spec.sha256), 64)
                self.assertIn("/resolve/", spec.url)
                self.assertEqual(spec.category, "Ingrandimento")

    def test_missing_and_corrupt_components_are_reported(self):
        path = external_components.component_path("inspyrenet", self.root)
        self.assertEqual(external_components.component_status("inspyrenet", self.root), "missing")
        path.parent.mkdir(parents=True)
        path.write_bytes(b"corrupt")
        self.assertEqual(external_components.component_status("inspyrenet", self.root), "corrupt")

    def test_install_downloads_verifies_and_atomically_installs(self):
        progress = []
        with patch.object(external_components, "COMPONENTS", self.catalog), patch.object(
            external_components, "urlopen", return_value=_Response(self.data)
        ) as open_url:
            path = external_components.install_component(
                "inspyrenet", self.root, progress=lambda current, total: progress.append((current, total))
            )
            self.assertEqual(external_components.component_status("inspyrenet", self.root), "installed")
        open_url.assert_called_once_with(self.spec.url, timeout=30)
        self.assertEqual(path.read_bytes(), self.data)
        self.assertEqual(progress[-1], (len(self.data), len(self.data)))
        self.assertEqual(list(path.parent.glob("*.part")), [])

    def test_invalid_download_is_removed_and_never_installed(self):
        with patch.object(external_components, "COMPONENTS", self.catalog), patch.object(
            external_components, "urlopen", return_value=_Response(bytes(len(self.data)))
        ):
            with self.assertRaisesRegex(ValueError, "hash SHA-256"):
                external_components.install_component("inspyrenet", self.root)
        path = external_components.component_path("inspyrenet", self.root)
        self.assertFalse(path.exists())
        self.assertEqual(list(path.parent.glob("*.part")), [])

    def test_cancelled_download_removes_partial_file(self):
        cancel = threading.Event()

        def stop_after_chunk(current, _total):
            cancel.set()

        with patch.object(external_components, "COMPONENTS", self.catalog), patch.object(
            external_components, "urlopen", return_value=_Response(self.data)
        ):
            with self.assertRaises(external_components.DownloadCancelled):
                external_components.install_component(
                    "inspyrenet", self.root, progress=stop_after_chunk, cancel_event=cancel, chunk_size=4
                )
        path = external_components.component_path("inspyrenet", self.root)
        self.assertFalse(path.exists())
        self.assertEqual(list(path.parent.glob("*.part")), [])


if __name__ == "__main__":
    unittest.main()
