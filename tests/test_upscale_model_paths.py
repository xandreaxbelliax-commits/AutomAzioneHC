import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import upscale


class UpscaleModelPathTests(unittest.TestCase):
    def test_release_menu_only_contains_installable_models(self):
        self.assertEqual(set(upscale.MODELS), set(upscale.MODEL_INFO))
        self.assertEqual(set(upscale.MODELS), set(upscale.MODEL_COMPONENTS))
        for excluded in (
            "Real-CUGAN Pro — illustrazioni",
            "SPAN — Nomos8k veloce",
            "HAT-S — qualità (lento)",
        ):
            with self.subTest(model=excluded):
                self.assertNotIn(excluded, upscale.MODELS)

    def test_realesrgan_variants_route_to_managed_archive(self):
        names = (
            "Real-ESRGAN — generale",
            "Real-ESRGAN — anime",
            "Real-ESRGAN — anime veloce",
        )
        with TemporaryDirectory() as temp:
            root = Path(temp)
            official = root / "official"
            models = official / "models"
            models.mkdir(parents=True)
            (official / "realesrgan-ncnn-vulkan.exe").touch()
            for model in (
                "realesrgan-x4plus",
                "realesrgan-x4plus-anime",
                "realesr-animevideov3-x2",
                "realesr-animevideov3-x3",
                "realesr-animevideov3-x4",
            ):
                (models / f"{model}.param").touch()
                (models / f"{model}.bin").touch()
            with patch.object(upscale, "BASE", root):
                for name in names:
                    with self.subTest(model=name):
                        self.assertEqual(upscale.MODEL_COMPONENTS[name], "upscale-realesrgan-ncnn")
                        self.assertTrue(upscale.model_available(name))

    def test_new_catalog_models_resolve_through_managed_download_paths(self):
        cases = {
            "RealPLKSR HFA2k — illustrazioni": (
                "upscale-hfa2k-realplksr",
                "4xHFA2k_ludvae_realplksr_dysample.safetensors",
            ),
            "Real-HAT Sharper — dettagli e strutture": (
                "upscale-real-hat-sharper",
                "Real_HAT_GAN_sharper.pth",
            ),
        }
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for name, (component_id, filename) in cases.items():
                with self.subTest(model=name):
                    managed = root / filename
                    managed.touch()
                    with patch.object(upscale, "BASE", root), patch(
                        "external_components.component_path", return_value=managed
                    ) as component_path:
                        self.assertEqual(upscale.model_path(name), managed)
                        self.assertTrue(upscale.model_available(name))
                        component_path.assert_called_with(component_id)

    def test_pinned_safetensors_is_preferred_and_legacy_pth_still_works(self):
        name = "SPAN HFA2k — illustrazioni"
        with TemporaryDirectory() as temp:
            root = Path(temp)
            safe_path = root / "2xHFA2kSPAN.safetensors"
            legacy_path = root / upscale.MODELS[name]
            legacy_path.write_bytes(b"legacy")
            with patch.object(upscale, "BASE", root), patch(
                "external_components.component_path", return_value=safe_path
            ):
                self.assertEqual(upscale.model_path(name), legacy_path)
                self.assertTrue(upscale.model_available(name))
                safe_path.write_bytes(b"verified")
                self.assertEqual(upscale.model_path(name), safe_path)
                self.assertTrue(upscale.model_available(name))


if __name__ == "__main__":
    unittest.main()
