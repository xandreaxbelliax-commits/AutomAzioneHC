import unittest

from PIL import Image

from app import Studio
from editor import Document, Layer


class Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class SelectedMovePreviewTests(unittest.TestCase):
    def _studio(self, layer_count, composite_box):
        document = Document(Image.new("RGBA", (100, 100), (0, 0, 0, 0)))
        document.layer.pixels = Image.new("RGBA", (20, 20), (255, 0, 0, 255))
        for index in range(1, layer_count):
            document.layers.append(Layer(f"Layer {index}", Image.new("RGBA", (20, 20), (0, 255, 0, 128)), x=10, y=10))
        studio = Studio.__new__(Studio)
        studio.doc = document
        studio.selected_layer_revision = 3
        studio.selected_layer_indices = lambda include_active_fallback=False: list(range(layer_count))
        studio.adjustment_preview = None
        studio.view = Value("Trasparenza")
        cached_image = document.layer.pixels if composite_box is None else studio.composite_selected_region(
            document.layers, composite_box)
        cached_origin = (document.layer.x, document.layer.y) if composite_box is None else composite_box[:2]
        studio.isolated_preview_cache = (
            (id(document), document.composition_revision, 3, None, False, None, None, id(None), composite_box),
            cached_image,
            cached_origin,
        )
        return studio

    def test_selected_composite_moves_by_offset_without_recomposing(self):
        studio = self._studio(2, (0, 0, 100, 100))
        studio.capture_selected_move_source(studio.doc.layers)
        for layer in studio.doc.layers:
            layer.x += 5
            layer.y += 3

        preview = studio.selected_move_preview((20, 20, 40, 40))

        self.assertIsNotNone(preview)
        self.assertEqual(preview[1], (5, 3))

    def test_shifted_cached_composite_matches_exact_composition_in_view(self):
        studio = self._studio(2, (0, 0, 100, 100))
        studio.capture_selected_move_source(studio.doc.layers)
        for layer in studio.doc.layers:
            layer.x += 5
            layer.y += 3
        view = (20, 20, 70, 70)
        preview, origin = studio.selected_move_preview(view)

        shifted = studio.crop_viewport_source(preview, origin, view)
        exact = studio.composite_selected_region(studio.doc.layers, view)

        self.assertEqual(shifted.tobytes(), exact.tobytes())

    def test_multi_layer_preview_falls_back_when_view_exits_cached_region(self):
        studio = self._studio(2, (0, 0, 40, 40))
        studio.capture_selected_move_source(studio.doc.layers)
        for layer in studio.doc.layers:
            layer.x += 5
            layer.y += 3

        self.assertIsNone(studio.selected_move_preview((0, 0, 20, 20)))

    def test_single_layer_preview_keeps_transparent_viewport_outside_layer(self):
        studio = self._studio(1, None)
        studio.isolated_preview_cache = (
            (id(studio.doc), studio.doc.composition_revision, 3, None, False, None, None, id(None), None),
            studio.doc.layer.pixels,
            (studio.doc.layer.x, studio.doc.layer.y),
        )
        studio.capture_selected_move_source([studio.doc.layer])
        studio.doc.layer.x += 4
        studio.doc.layer.y += 2

        preview = studio.selected_move_preview((0, 0, 100, 100))

        self.assertIsNotNone(preview)
        self.assertEqual(preview[1], (4, 2))
        self.assertEqual(preview[0].size, (20, 20))


if __name__ == "__main__":
    unittest.main()
