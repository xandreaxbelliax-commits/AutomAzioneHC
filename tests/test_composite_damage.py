import unittest
import tempfile
from types import SimpleNamespace
from pathlib import Path

from PIL import Image

from editor import Document, Layer, cache_layer_alpha_info
from app import Studio


class CountingLayers(list):
    def __init__(self, values):
        super().__init__(values)
        self.index_reads = 0

    def __getitem__(self, index):
        self.index_reads += 1
        return super().__getitem__(index)


class CompositeDamageTests(unittest.TestCase):
    def make_document(self, count=180):
        layers = CountingLayers([
            Layer(f'Layer {index}', Image.new('RGBA', (2, 2), (index % 255, 80, 120, 96)), identity=f'layer:{index}')
            for index in range(count)
        ])
        document = Document(Image.new('RGBA', (32, 32)))
        document.layers = layers
        return document

    def test_selected_region_uses_cached_alpha_bounds_without_changing_pixels(self):
        document = Document(Image.new('RGBA', (10, 10), (0, 0, 0, 0)))
        pixels = Image.new('RGBA', (8, 8), (0, 0, 0, 0))
        for y in range(2, 6):
            for x in range(2, 6):
                pixels.putpixel((x, y), (90 + x, 110 + y, 170, 128))
        layer = Layer('Sparse', pixels, x=1, y=1, opacity=60)
        cache_layer_alpha_info(layer)
        crop_calls = []
        crop = layer.pixels.crop
        layer.pixels.crop = lambda box: (crop_calls.append(box), crop(box))[1]
        studio = SimpleNamespace(doc=document)

        actual = Studio.composite_selected_region(studio, [layer], (0, 0, 6, 6))
        expected_full = Image.new('RGBA', document.size, (0, 0, 0, 0))
        expected_full.alpha_composite(document.display_pixels(layer), dest=(layer.x, layer.y))
        expected = expected_full.crop((0, 0, 6, 6))

        self.assertEqual(actual.tobytes(), expected.tobytes())
        self.assertEqual(crop_calls, [(2, 2, 5, 5)])

    def test_selected_region_skips_a_known_empty_layer(self):
        document = Document(Image.new('RGBA', (8, 8), (0, 0, 0, 0)))
        layer = Layer('Empty', Image.new('RGBA', (8, 8), (0, 0, 0, 0)))
        cache_layer_alpha_info(layer)
        crop = layer.pixels.crop
        layer.pixels.crop = lambda box: (_ for _ in ()).throw(AssertionError('empty layers should not be cropped'))

        result = Studio.composite_selected_region(SimpleNamespace(doc=document), [layer], (0, 0, 8, 8))

        self.assertEqual(result.getbbox(), None)
        layer.pixels.crop = crop

    def test_display_composite_reuses_only_a_fully_opaque_canvas_layer(self):
        document = Document(Image.new('RGBA', (8, 6), (20, 40, 60, 255)))
        top = document.layer.pixels

        shown = document.composite_for_display()

        self.assertIs(shown, top)
        exported = document.composite()
        self.assertIsNot(exported, top)
        self.assertEqual(exported.tobytes(), top.tobytes())
        exported.putpixel((0, 0), (255, 0, 0, 255))
        self.assertEqual(top.getpixel((0, 0)), (20, 40, 60, 255))

        top.putpixel((1, 1), (90, 80, 70, 255))
        self.assertEqual(document.composite_for_display().getpixel((1, 1)), (90, 80, 70, 255))

    def test_display_composite_copies_when_top_layer_is_not_opaque_or_full_canvas(self):
        translucent = Document(Image.new('RGBA', (8, 6), (20, 40, 60, 128)))
        self.assertIsNot(translucent.composite_for_display(), translucent.layer.pixels)

        document = Document(Image.new('RGBA', (8, 6), (0, 0, 0, 0)))
        small = Layer('Small', Image.new('RGBA', (4, 3), (200, 100, 50, 255)), 2, 1)
        document.layers.append(small)
        shown = document.composite_for_display()
        self.assertIsNot(shown, small.pixels)
        self.assertEqual(shown.tobytes(), document.composite().tobytes())

    def test_opened_opaque_image_uses_layer_pixels_as_display_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'opaque.png'
            Image.new('RGBA', (12, 9), (30, 90, 150, 255)).save(path)

            loaded = Studio._read_document(str(path))
            document, display = loaded[2], loaded[5]

        self.assertIs(display, document.layer.pixels)
        self.assertEqual(display.size, document.size)
        self.assertEqual(display.getpixel((3, 4)), (30, 90, 150, 255))

    @staticmethod
    def reference_region(document, box):
        x0, y0, x1, y1 = box
        result = Image.new('RGBA', (x1 - x0, y1 - y0))
        for layer in document.layers:
            if not layer.visible or not layer.opacity:
                continue
            left = max(x0, layer.x)
            top = max(y0, layer.y)
            right = min(x1, layer.x + layer.pixels.width)
            bottom = min(y1, layer.y + layer.pixels.height)
            if right <= left or bottom <= top:
                continue
            tile = layer.pixels.crop((left - layer.x, top - layer.y, right - layer.x, bottom - layer.y))
            result.alpha_composite(document.display_pixels(layer, tile), (left - x0, top - y0))
        return result

    def test_damage_region_reuses_prefix_and_keeps_repeated_changes_exact(self):
        document = self.make_document()
        document.composite()
        box = (0, 0, 2, 2)
        changed_indices = (135,)

        document.layers[135].visible = False
        document.changed(invalidate_composite=False)
        base_revision = document.composition_revision - 1
        document.layers.index_reads = 0
        result = document.composite_region_from_changes(box, changed_indices, base_revision)

        self.assertEqual(result.tobytes(), self.reference_region(document, box).tobytes())
        self.assertLess(document.layers.index_reads, len(document.layers))
        self.assertEqual(document._composite_cache_revision, document.composition_revision)

        document.layers[72].visible = False
        document.changed(invalidate_composite=False)
        base_revision = document.composition_revision - 1
        document.composite_region_from_changes(box, (72,), base_revision)
        self.assertEqual(document.composite().crop(box).tobytes(), self.reference_region(document, box).tobytes())

        document.layers[135].visible = True
        document.changed(invalidate_composite=False)
        base_revision = document.composition_revision - 1
        document.composite_region_from_changes(box, (135,), base_revision)
        self.assertEqual(document.composite().crop(box).tobytes(), self.reference_region(document, box).tobytes())

    def test_damage_composition_falls_back_if_cache_was_invalidated(self):
        document = self.make_document(12)
        document.composite()
        document.layers[7].visible = False
        document.changed()
        box = (0, 0, 2, 2)

        result = document.composite_region_from_changes(box, (7,), document.composition_revision - 1)

        self.assertEqual(result.tobytes(), self.reference_region(document, box).tobytes())
        self.assertIsNone(document._composite_cache)

    def test_studio_damage_tracker_merges_changed_layer_indices(self):
        document = self.make_document(80)
        studio = SimpleNamespace(
            doc=document,
            paint_dirty=None,
            cached_revision=(id(document), 0),
            composition_damage=None,
            composition_damage_base_revision=None,
            composition_damage_revision=None,
            composition_damage_layer_indices=None,
            layer_rows=list(range(len(document.layers))),
            layer_row_by_identity={layer.identity: index for index, layer in enumerate(document.layers)},
            start_composition_preview=lambda: None,
            clear_composition_damage=lambda: None,
        )

        document.changed(invalidate_composite=False)
        self.assertTrue(Studio.record_composition_damage(studio, [document.layers[10]], 0))
        document.changed(invalidate_composite=False)
        self.assertTrue(Studio.record_composition_damage(studio, [document.layers[60]], 1))

        self.assertEqual(studio.composition_damage_base_revision, 0)
        self.assertEqual(studio.composition_damage_layer_indices, (10, 60))


if __name__ == '__main__':
    unittest.main()
