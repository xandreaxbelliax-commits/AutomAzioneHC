import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

import engine


class EngineModelInstallGateTests(unittest.TestCase):
    def test_only_models_in_the_explicit_component_catalog_are_selectable(self):
        self.assertEqual(list(engine.MODELS.values()), ["inspyrenet-onnx", "birefnet-dynamic"])

    def test_unreviewed_rembg_model_is_rejected_without_creating_a_session(self):
        worker = engine.Engine()
        with self.assertRaisesRegex(RuntimeError, "non è ancora stato verificato"):
            worker.predict(Image.new("RGBA", (2, 2)), "silueta")
        self.assertIsNone(worker.session)
        self.assertIsNone(worker.model)

    def test_missing_inspyrenet_requires_explicit_install(self):
        with TemporaryDirectory() as temp, patch.object(
            engine, "component_path", return_value=Path(temp) / "missing.onnx"
        ), patch.object(engine, "verify_component", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "Gestione componenti IA.*Installa"):
                engine._inspyrenet_model_path()


if __name__ == "__main__":
    unittest.main()
