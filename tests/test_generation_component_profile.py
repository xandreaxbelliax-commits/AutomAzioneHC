import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import generation


class GenerationComponentProfileTests(unittest.TestCase):
    def test_installed_flux2_files_appear_as_a_ready_profile(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_path = root / "config" / "profiles.json"
            catalog_path.parent.mkdir()
            catalog_path.write_text(json.dumps({"profiles": []}), encoding="utf-8")
            model_paths = {
                "model": root / "generation" / "diffusion_models" / "flux-2-klein-4b.safetensors",
                "llm": root / "generation" / "text_encoders" / "qwen_3_4b.safetensors",
                "vae": root / "generation" / "vae" / "flux2-vae.safetensors",
            }
            for path in model_paths.values():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"mock model")
            executable = root / "engine" / "bin" / "sd-cli.exe"
            executable.parent.mkdir(parents=True)
            executable.write_bytes(b"mock engine")

            with patch("generation.model_dir", return_value=root), patch(
                "generation.external_components.component_status", return_value="installed"
            ):
                profiles = generation.load_profile_catalog(catalog_path)

        profile = profiles["flux2_klein_4b"]
        self.assertEqual(profile["status"], "files_verified_untested")
        self.assertEqual(Path(profile["paths"]["executable"]), executable)
        for key, path in model_paths.items():
            self.assertEqual(Path(profile["paths"][key]), path)
        self.assertEqual(profile["runtime"], {"steps": 4, "cfg_scale": 1})

    def test_incomplete_flux2_install_is_visible_but_not_marked_ready(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_path = root / "profiles.json"
            catalog_path.write_text("{}", encoding="utf-8")
            with patch("generation.model_dir", return_value=root):
                profiles = generation.load_profile_catalog(catalog_path)

        profile = profiles["flux2_klein_4b"]
        self.assertEqual(profile["status"], "incomplete")
        self.assertEqual(profile["paths"]["executable"], "")
        self.assertEqual(profile["paths"]["model"], "")

    def test_installed_sd15_model_and_engine_appear_as_a_ready_profile(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_path = root / "config" / "profiles.json"
            catalog_path.parent.mkdir()
            catalog_path.write_text("{}", encoding="utf-8")
            model = root / "generation" / "checkpoints" / "v1-5-pruned-emaonly.safetensors"
            executable = root / "engine" / "sd-cli.exe"
            model.parent.mkdir(parents=True)
            executable.parent.mkdir(parents=True)
            model.write_bytes(b"mock sd15")
            executable.write_bytes(b"mock engine")
            with patch("generation.model_dir", return_value=root), patch(
                "generation.external_components.component_status", return_value="installed"
            ):
                profiles = generation.load_profile_catalog(catalog_path)

        profile = profiles["sd15"]
        self.assertEqual(profile["status"], "files_verified_untested")
        self.assertEqual(Path(profile["paths"]["model"]), model)
        self.assertEqual(Path(profile["paths"]["executable"]), executable)
        self.assertEqual(profile["runtime"], {"steps": 20, "cfg_scale": 7})

    def test_sd15_profile_stays_incomplete_until_both_components_are_installed(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_path = root / "profiles.json"
            catalog_path.write_text("{}", encoding="utf-8")
            with patch("generation.model_dir", return_value=root), patch(
                "generation.external_components.component_status", return_value="missing"
            ):
                profiles = generation.load_profile_catalog(catalog_path)

        profile = profiles["sd15"]
        self.assertEqual(profile["status"], "incomplete")
        self.assertEqual(profile["paths"]["model"], "")
        self.assertEqual(profile["paths"]["executable"], "")

    def test_manual_generation_profiles_show_specific_license_warnings(self):
        flux3 = generation.PROFILES["FLUX.3 Image Klein"]
        qwen = generation.PROFILES["Qwen-Image 2.1"]
        self.assertIn("utenti qualificati", flux3["license_note"])
        self.assertTrue(flux3["license_url"].startswith("https://"))
        self.assertIn("per uso commerciale", qwen["license_note"])
        self.assertTrue(qwen["license_url"].endswith("/LICENSE"))


if __name__ == "__main__":
    unittest.main()
