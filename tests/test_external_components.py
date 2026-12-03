import hashlib
import io
import json
import threading
import unittest
import zipfile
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
            "upscale-hfa2k-realplksr": ("4xHFA2k_ludvae_realplksr_dysample.safetensors", None),
            "upscale-lexica-dat2": ("4xLexicaDAT2_otf.safetensors", 139_792_588),
            "upscale-realwebphoto-atd": ("4xRealWebPhoto_v3_atd.safetensors", 81_689_540),
            "upscale-real-hat-sharper": ("Real_HAT_GAN_sharper.pth", 170_277_017),
        }
        for component_id, (filename, size) in expected.items():
            with self.subTest(component=component_id):
                spec = external_components.get_component(component_id)
                self.assertEqual(external_components.component_path(component_id, self.root), self.root / "upscale" / filename)
                self.assertEqual(spec.expected_size, size)
                self.assertEqual(len(spec.sha256), 64)
                self.assertIn("/resolve/", spec.url)
                self.assertEqual(spec.category, "Ingrandimento")

    def test_realesrgan_archive_is_pinned_and_warns_about_weight_rights(self):
        spec = external_components.get_component("upscale-realesrgan-ncnn")
        self.assertTrue(spec.archive)
        self.assertEqual(
            external_components.component_path(spec.id, self.root),
            self.root / "upscale" / "official",
        )
        self.assertIn("v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip", spec.url)
        self.assertEqual(
            spec.sha256,
            "abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d",
        )
        self.assertEqual(spec.category, "Ingrandimento")
        self.assertTrue({
            "realesrgan-ncnn-vulkan.exe",
            "realesrgan-x4plus.param",
            "realesrgan-x4plus.bin",
        }.issubset(set(spec.required_files)))
        self.assertIn("non chiarita", spec.license_name)
        self.assertIn("commercial", spec.use_note.lower())
        self.assertIn("issues/677", spec.clarification_url)

    def test_new_upscalers_pin_sources_and_commercially_permissive_licenses(self):
        plksr = external_components.get_component("upscale-hfa2k-realplksr")
        self.assertIn("96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc", plksr.url)
        self.assertEqual(plksr.sha256, "392c1e812c1092ec3947a45d04c62f5a1b07c2e5c317b7796cd8d6f095e5a03b")
        self.assertEqual(plksr.license_name, "CC BY 4.0")
        self.assertIn("CC-BY-0.4", plksr.use_note)
        self.assertIn("CC BY 4.0", plksr.use_note)
        hat = external_components.get_component("upscale-real-hat-sharper")
        self.assertIn("8403819bcbf5959d54c72383f0725f2525472d30", hat.url)
        self.assertEqual(hat.sha256, "5800b67136006eb8cab3b4ed7c8d73b6a195bb18e6cc709b674f9aa069c00271")
        self.assertEqual(hat.license_name, "Apache-2.0")

    def test_flux2_klein_files_are_pinned_and_match_the_sd_cpp_recipe(self):
        expected = {
            "generation-flux2-klein-4b": (
                "flux-2-klein-4b.safetensors", 7_751_105_712,
                "ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343",
                "diffusion_models",
            ),
            "generation-qwen3-4b": (
                "qwen_3_4b.safetensors", 8_044_982_048,
                "6c671498573ac2f7a5501502ccce8d2b08ea6ca2f661c458e708f36b36edfc5a",
                "text_encoders",
            ),
            "generation-flux2-vae": (
                "flux2-vae.safetensors", 336_211_292,
                "868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3",
                "vae",
            ),
        }
        revision = "5b3abca5c0dc1ecd4eaf3340868d09063fc1c965"
        for component_id, (filename, size, digest, family) in expected.items():
            with self.subTest(component=component_id):
                spec = external_components.get_component(component_id)
                path = external_components.component_path(component_id, self.root)
                self.assertEqual(path.name, filename)
                self.assertEqual(path.parent.name, family)
                self.assertEqual(spec.expected_size, size)
                self.assertEqual(spec.sha256, digest)
                self.assertIn(revision, spec.url)
                self.assertEqual(spec.license_name, "Apache-2.0")
                self.assertEqual(spec.category, "Generazione")

    def test_sd15_controlnet_and_lcm_are_pinned_external_downloads(self):
        expected = {
            "generation-sd15": (
                "v1-5-pruned-emaonly.safetensors", 4_265_146_304,
                "6ce0161689b3853acaa03779ec93eafe75a02f4ced659bee03f50797806fa2fa",
                "checkpoints", "CreativeML OpenRAIL-M", "Generazione",
            ),
            "generation-controlnet-canny": (
                "control_v11p_sd15_canny.pth", 1_445_234_681,
                "f99cfe4c70910e38e3fece9918a4979ed7d3dcf9b81cee293e1755363af5406a",
                "controlnet", "CreativeML OpenRAIL-M", "Modifica strutturale",
            ),
            "generation-lcm-lora-sd15": (
                "lcm-lora-sdv1-5.safetensors", None,
                "8f90d840e075ff588a58e22c6586e2ae9a6f7922996ee6649a7f01072333afe4",
                "loras", "OpenRAIL++", "Generazione",
            ),
        }
        for component_id, (filename, size, digest, family, license_name, category) in expected.items():
            with self.subTest(component=component_id):
                spec = external_components.get_component(component_id)
                path = external_components.component_path(component_id, self.root)
                self.assertEqual(path.name, filename)
                self.assertEqual(path.parent.name, family)
                self.assertEqual(spec.expected_size, size)
                self.assertEqual(spec.sha256, digest)
                self.assertIn("/resolve/", spec.url)
                self.assertEqual(spec.license_name, license_name)
                self.assertEqual(spec.category, category)

    def test_windows_vulkan_engine_is_pinned_with_upstream_notices(self):
        spec = external_components.get_component("generation-engine-vulkan")
        self.assertTrue(spec.archive)
        self.assertEqual(external_components.component_path(spec.id, self.root), self.root / "engine")
        self.assertEqual(spec.expected_size, 31_139_756)
        self.assertEqual(spec.sha256, "9373dc79588d8c251dd7d775ec2b75008515f354b4de836b33b64bf3848f3a96")
        self.assertIn("master-1171-f93d45b", spec.url)
        self.assertIn("sd-cli.exe", spec.required_files)
        self.assertIn("stable-diffusion.cpp.txt", spec.required_files)
        self.assertEqual(spec.license_name, "MIT")

    def test_video_ffmpeg_is_an_explicit_pinned_lgpl_component(self):
        spec = external_components.get_component("ffmpeg-lgpl")
        self.assertTrue(spec.archive)
        self.assertEqual(external_components.component_path(spec.id, self.root), self.root / "video" / "ffmpeg-n9.1-lgpl")
        self.assertEqual(spec.sha256, "b6542fbb6d391bab3c52f77210e2403b3804b90241c3099f8497d8f4ca772536")
        self.assertIn("n9.1", spec.url)
        self.assertEqual(spec.license_name, "LGPL-2.1-or-later · build LGPL")
        self.assertEqual(spec.category, "Video")
        self.assertEqual(spec.required_files, ("ffmpeg.exe",))

    def test_archive_install_checks_hash_and_extracts_files(self):
        files = {
            "sd-cli.exe": b"fake cli",
            "stable-diffusion.cpp.txt": b"MIT notice",
            "ggml.txt": b"ggml notice",
            "libwebm.txt": b"webm notice",
            "libwebp.txt": b"webp notice",
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        data = buffer.getvalue()
        spec = replace(
            external_components.get_component("generation-engine-vulkan"),
            url="https://example.invalid/engine.zip",
            sha256=hashlib.sha256(data).hexdigest(),
            relative_path=Path("engine"),
            expected_size=len(data),
        )
        with patch.object(external_components, "COMPONENTS", {spec.id: spec}), patch.object(
            external_components, "urlopen", return_value=_Response(data)
        ):
            destination = external_components.install_component(spec.id, self.root)
            self.assertEqual(external_components.component_status(spec.id, self.root), "installed")
        self.assertEqual((destination / "sd-cli.exe").read_bytes(), files["sd-cli.exe"])
        self.assertEqual((destination / "libwebp.txt").read_bytes(), files["libwebp.txt"])
        self.assertEqual(list(self.root.glob("*.part")), [])

    def test_archive_install_rejects_path_traversal(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("../outside.txt", b"should not escape")
        data = buffer.getvalue()
        spec = replace(
            external_components.get_component("generation-engine-vulkan"),
            url="https://example.invalid/engine.zip",
            sha256=hashlib.sha256(data).hexdigest(),
            relative_path=Path("engine"),
            expected_size=len(data),
        )
        with patch.object(external_components, "COMPONENTS", {spec.id: spec}), patch.object(
            external_components, "urlopen", return_value=_Response(data)
        ):
            with self.assertRaisesRegex(ValueError, "percorso non sicuro"):
                external_components.install_component(spec.id, self.root)
        self.assertFalse((self.root / "outside.txt").exists())
        self.assertEqual(list(self.root.glob("*.part")), [])

    def test_archive_status_rejects_path_traversal_in_local_manifest(self):
        spec = external_components.get_component("generation-engine-vulkan")
        destination = external_components.component_path(spec.id, self.root)
        destination.mkdir(parents=True)
        outside = self.root / "sd-cli.exe"
        outside.write_bytes(b"outside")
        files = {"../sd-cli.exe": hashlib.sha256(outside.read_bytes()).hexdigest()}
        for name in spec.required_files[1:]:
            path = destination / name
            path.write_bytes(name.encode())
            files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        (destination / ".automazionehc-component.json").write_text(
            json.dumps({
                "component_id": spec.id,
                "archive_sha256": spec.sha256,
                "files": files,
            }),
            encoding="utf-8",
        )
        with patch.object(external_components, "COMPONENTS", {spec.id: spec}):
            self.assertEqual(external_components.component_status(spec.id, self.root), "corrupt")

    def test_archive_member_rejects_windows_alternate_stream_and_device_names(self):
        for path in ("folder/file.txt:stream", "CON.txt", "name.", "name "):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    external_components._safe_member_path(path)

    def test_missing_and_corrupt_components_are_reported(self):
        path = external_components.component_path("inspyrenet", self.root)
        self.assertEqual(external_components.component_status("inspyrenet", self.root), "missing")
        path.parent.mkdir(parents=True)
        path.write_bytes(b"corrupt")
        self.assertEqual(external_components.component_status("inspyrenet", self.root), "corrupt")

    def test_remove_component_deletes_only_its_verified_model_and_marker(self):
        with patch.object(external_components, "COMPONENTS", self.catalog):
            path = external_components.component_path("inspyrenet", self.root)
            path.parent.mkdir(parents=True)
            path.write_bytes(self.data)
            external_components._write_verified_file_marker(path, self.spec)
            neighbor = path.parent / "keep-me.txt"
            neighbor.write_text("unrelated user data", encoding="utf-8")

            removed = external_components.remove_component("inspyrenet", self.root)

            self.assertEqual(removed, path)
            self.assertFalse(path.exists())
            self.assertFalse(path.with_name(path.name + ".aahc-verified.json").exists())
            self.assertTrue(neighbor.is_file())
            self.assertEqual(external_components.component_status("inspyrenet", self.root), "missing")

    def test_remove_component_refuses_an_unmanaged_file(self):
        with patch.object(external_components, "COMPONENTS", self.catalog):
            path = external_components.component_path("inspyrenet", self.root)
            path.parent.mkdir(parents=True)
            path.write_bytes(b"user file")

            with self.assertRaisesRegex(ValueError, "gestore componenti"):
                external_components.remove_component("inspyrenet", self.root)

            self.assertEqual(path.read_bytes(), b"user file")

    def test_remove_archive_component_keeps_untracked_files(self):
        files = {
            "sd-cli.exe": b"fake cli",
            "stable-diffusion.cpp.txt": b"MIT notice",
            "ggml.txt": b"ggml notice",
            "libwebm.txt": b"webm notice",
            "libwebp.txt": b"webp notice",
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        data = buffer.getvalue()
        spec = replace(
            external_components.get_component("generation-engine-vulkan"),
            url="https://example.invalid/engine.zip",
            sha256=hashlib.sha256(data).hexdigest(),
            relative_path=Path("engine"),
            expected_size=len(data),
        )
        with patch.object(external_components, "COMPONENTS", {spec.id: spec}), patch.object(
            external_components, "urlopen", return_value=_Response(data)
        ):
            destination = external_components.install_component(spec.id, self.root)
            untracked = destination / "personal-note.txt"
            untracked.write_text("keep", encoding="utf-8")

            external_components.remove_component(spec.id, self.root)

            self.assertTrue(untracked.is_file())
            self.assertFalse((destination / "sd-cli.exe").exists())
            self.assertFalse((destination / ".automazionehc-component.json").exists())
            self.assertEqual(external_components.component_status(spec.id, self.root), "missing")

    def test_remove_archive_component_rejects_traversal_manifest(self):
        spec = external_components.get_component("generation-engine-vulkan")
        destination = external_components.component_path(spec.id, self.root)
        destination.mkdir(parents=True)
        outside = self.root / "keep.exe"
        outside.write_bytes(b"do not delete")
        (destination / ".automazionehc-component.json").write_text(
            json.dumps({
                "component_id": spec.id,
                "archive_sha256": spec.sha256,
                "files": {
                    "../keep.exe": hashlib.sha256(outside.read_bytes()).hexdigest(),
                    **{name: "0" * 64 for name in spec.required_files},
                },
            }),
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "percorso non sicuro"):
            external_components.remove_component(spec.id, self.root)

        self.assertEqual(outside.read_bytes(), b"do not delete")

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

    def test_verified_model_status_uses_cached_file_metadata(self):
        with patch.object(external_components, "COMPONENTS", self.catalog), patch.object(
            external_components, "urlopen", return_value=_Response(self.data)
        ):
            path = external_components.install_component("inspyrenet", self.root)
            marker = path.with_name(path.name + ".aahc-verified.json")
            self.assertTrue(marker.is_file())
            with patch.object(external_components, "_file_sha256", side_effect=AssertionError("unexpected rehash")):
                self.assertEqual(external_components.component_status("inspyrenet", self.root), "installed")

    def test_invalid_download_is_removed_and_never_installed(self):
        with patch.object(external_components, "COMPONENTS", self.catalog), patch.object(
            external_components, "urlopen", return_value=_Response(bytes(len(self.data)))
        ):
            with self.assertRaisesRegex(ValueError, "hash SHA-256"):
                external_components.install_component("inspyrenet", self.root)
        path = external_components.component_path("inspyrenet", self.root)
        self.assertFalse(path.exists())
        self.assertEqual(list(path.parent.glob("*.part")), [])

    def test_download_stops_as_soon_as_expected_size_is_exceeded(self):
        oversized = self.data + b"unexpected trailing bytes"
        with patch.object(external_components, "COMPONENTS", self.catalog), patch.object(
            external_components, "urlopen", return_value=_Response(oversized)
        ):
            with self.assertRaisesRegex(ValueError, "Dimensione non valida"):
                external_components.install_component("inspyrenet", self.root, chunk_size=4)
        path = external_components.component_path("inspyrenet", self.root)
        self.assertFalse(path.exists())
        self.assertEqual(list(path.parent.glob("*.part")), [])

    def test_download_without_published_size_still_has_a_hard_limit(self):
        oversized = self.data + b"unexpected trailing bytes"
        spec = replace(self.spec, expected_size=None)
        with patch.object(external_components, "COMPONENTS", {spec.id: spec}), patch.object(
            external_components, "MAX_UNSIZED_DOWNLOAD", len(self.data)
        ), patch.object(external_components, "urlopen", return_value=_Response(oversized)):
            with self.assertRaisesRegex(ValueError, "limite consentito"):
                external_components.install_component(spec.id, self.root, chunk_size=4)
        path = external_components.component_path(spec.id, self.root)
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
