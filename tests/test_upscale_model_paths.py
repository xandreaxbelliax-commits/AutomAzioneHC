import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import upscale


class UpscaleModelPathTests(unittest.TestCase):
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
