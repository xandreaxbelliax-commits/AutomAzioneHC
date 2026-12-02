import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app import Studio


class ContentFillUiTests(unittest.TestCase):
    def test_fill_sampled_from_all_layers_writes_only_selected_pixels(self):
        target = Image.new("RGBA", (5, 4), (20, 30, 40, 255))
        selection = Image.new("L", target.size, 0)
        selection.paste(255, (1, 1, 4, 3))
        sampled = Image.new("RGBA", target.size, (80, 90, 100, 255))
        reconstructed = Image.new("RGBA", target.size, (200, 150, 100, 255))
        layer = SimpleNamespace(identity="layer-1", pixels=target, x=0, y=0)
        document = SimpleNamespace(
            layer=layer,
            selection=selection,
            snapshot_for_composition=lambda: object(),
        )
        jobs = []
        studio = Studio.__new__(Studio)
        studio.doc = document
        studio.busy = False
        studio.preview_ai = SimpleNamespace(set=lambda _value: None)
        studio.content_sample_all = SimpleNamespace(get=lambda: True)
        studio.content_sampling = SimpleNamespace(get=lambda: "Rettangolare")
        studio.content_blend = SimpleNamespace(get=lambda: 0)
        studio.content_engine = SimpleNamespace(get=lambda: "PatchMatch")
        studio.content_method = SimpleNamespace(get=lambda: "Texture e dettagli")
        studio.content_patch = SimpleNamespace(get=lambda: 11)
        studio.content_context = SimpleNamespace(get=lambda: 96)
        studio.content_adaptation = SimpleNamespace(get=lambda: "Predefinito")
        studio.events = SimpleNamespace(put=lambda _event: None)
        studio.run_job = lambda worker, _label: jobs.append(worker)

        with patch.object(Studio, "finish_selection", return_value=True), \
             patch.object(Studio, "_content_fill_composite", return_value=sampled), \
             patch("app.reconstruct", return_value=reconstructed):
            Studio.content_fill(studio)
            result_type, result, identity = jobs[0]()

        self.assertEqual(result_type, "content_fill")
        self.assertEqual(identity, layer.identity)
        for y in range(target.height):
            for x in range(target.width):
                expected = reconstructed.getpixel((x, y)) if selection.getpixel((x, y)) else target.getpixel((x, y))
                self.assertEqual(result.getpixel((x, y)), expected)


if __name__ == "__main__":
    unittest.main()
