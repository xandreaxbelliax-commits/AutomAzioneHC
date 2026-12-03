import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import structural_edit_backend


class StructuralEditComponentTests(unittest.TestCase):
    def test_managed_sd15_controlnet_and_lcm_are_used_after_install(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            engine_root = root / "engine"
            files = {
                "generation-engine-vulkan": engine_root,
                "generation-sd15": root / "generation" / "checkpoints" / "sd15.safetensors",
                "generation-controlnet-canny": root / "generation" / "controlnet" / "canny.pth",
                "generation-lcm-lora-sd15": root / "generation" / "loras" / "lcm.safetensors",
            }
            engine_root.mkdir(parents=True)
            for component_id, path in files.items():
                if component_id == "generation-engine-vulkan":
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"mock component")
            engine_executable = engine_root / "sd-cli.exe"
            engine_executable.write_bytes(b"mock engine")
            config = root / "generation_config.json"
            config.write_text(json.dumps({"profiles": {"SD 1.5": {}}}), encoding="utf-8")

            with patch.object(structural_edit_backend.generation, "CONFIG", config), patch(
                "structural_edit_backend.external_components.component_path",
                side_effect=lambda component_id: files[component_id],
            ):
                settings = structural_edit_backend.default_settings()

        self.assertEqual(Path(settings["executable"]), engine_executable)
        self.assertEqual(Path(settings["model"]), files["generation-sd15"])
        self.assertEqual(Path(settings["control_net"]), files["generation-controlnet-canny"])
        self.assertEqual(Path(settings["lcm_lora"]), files["generation-lcm-lora-sd15"])

    def test_existing_valid_user_paths_take_precedence_over_managed_defaults(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            overrides = {
                "executable": root / "custom.exe",
                "model": root / "custom.safetensors",
                "control_net": root / "custom-control.pth",
                "lcm_lora": root / "custom-lora.safetensors",
            }
            for path in overrides.values():
                path.write_bytes(b"user component")
            config = root / "generation_config.json"
            config.write_text(json.dumps({"profiles": {"SD 1.5": {key: str(path) for key, path in overrides.items()}}}), encoding="utf-8")

            with patch.object(structural_edit_backend.generation, "CONFIG", config), patch(
                "structural_edit_backend.external_components.component_path",
                side_effect=AssertionError("valid user paths should be retained"),
            ):
                settings = structural_edit_backend.default_settings()

        for key, path in overrides.items():
            self.assertEqual(Path(settings[key]), path)


if __name__ == "__main__":
    unittest.main()
