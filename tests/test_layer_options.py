import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

from editor import Document, Layer


class LayerOptionsTests(unittest.TestCase):
    def test_blend_mode_multiplies_source_and_destination(self):
        document = Document(Image.new('RGBA', (1, 1), (100, 100, 100, 255)))
        top = Layer('Multiply', Image.new('RGBA', (1, 1), (128, 128, 128, 255)),
                    blend_mode='multiply')
        document.layers.append(top)

        self.assertEqual(document.composite().getpixel((0, 0)), (50, 50, 50, 255))

    def test_clipped_layer_uses_alpha_of_nearest_unclipped_layer(self):
        document = Document(Image.new('RGBA', (2, 1), (0, 0, 0, 0)))
        base = Layer('Base', Image.new('RGBA', (2, 1), (0, 0, 255, 0)))
        base.pixels.putpixel((0, 0), (0, 0, 255, 255))
        clipped = Layer('Clipped', Image.new('RGBA', (2, 1), (255, 0, 0, 255)),
                        clipped_to_below=True)
        document.layers = [base, clipped]

        composite = document.composite()
        self.assertEqual(composite.getpixel((0, 0)), (255, 0, 0, 255))
        self.assertEqual(composite.getpixel((1, 0)), (0, 0, 0, 0))

    def test_clipped_layer_without_base_is_not_rendered_unclipped(self):
        document = Document(Image.new('RGBA', (1, 1), (0, 0, 0, 0)))
        document.layers = [Layer('Clipped', Image.new('RGBA', (1, 1), (255, 0, 0, 255)),
                                 clipped_to_below=True)]

        self.assertEqual(document.composite().getpixel((0, 0)), (0, 0, 0, 0))

    def test_hidden_clipping_base_hides_its_clipped_layers(self):
        document = Document(Image.new('RGBA', (1, 1), (0, 0, 0, 0)))
        base = Layer('Base', Image.new('RGBA', (1, 1), (0, 0, 255, 255)), visible=False)
        clipped = Layer('Clipped', Image.new('RGBA', (1, 1), (255, 0, 0, 255)),
                        clipped_to_below=True)
        document.layers = [base, clipped]

        self.assertEqual(document.composite().getpixel((0, 0)), (0, 0, 0, 0))

    def test_groups_can_toggle_visibility_select_all_members_and_ungroup(self):
        document = Document(Image.new('RGBA', (1, 1), (0, 0, 0, 0)))
        document.layers = [
            Layer('A', Image.new('RGBA', (1, 1), (255, 0, 0, 255))),
            Layer('B', Image.new('RGBA', (1, 1), (0, 255, 0, 255))),
        ]
        group_id = document.group_layers([0, 1], 'Personaggio')

        self.assertEqual(document.group_indices(group_id), [0, 1])
        self.assertEqual(document.composite().getpixel((0, 0)), (0, 255, 0, 255))
        document.set_group_visible(group_id, False)
        self.assertEqual(document.composite().getpixel((0, 0)), (0, 0, 0, 0))
        document.ungroup_layers([1])
        self.assertFalse(any(layer.group_id for layer in document.layers))

    def test_pixel_lock_prevents_paint_and_fill(self):
        document = Document(Image.new('RGBA', (4, 4), (0, 0, 0, 0)))
        document.layer.lock_pixels = True
        original = document.layer.pixels.copy()

        with self.assertRaisesRegex(ValueError, 'bloccato'):
            document.paint((2, 2), 1, erase=False, color='#ff0000')
        with self.assertRaisesRegex(ValueError, 'bloccato'):
            document.fill('#00ff00')
        self.assertEqual(np.asarray(document.layer.pixels).tolist(), np.asarray(original).tolist())
        self.assertEqual(document.history, [])

    def test_alpha_lock_preserves_alpha_and_position_lock_rejects_spatial_edits(self):
        document = Document(Image.new('RGBA', (4, 4), (80, 90, 100, 255)))
        document.layer.lock_alpha = True
        document.layer.lock_position = True
        document.paint((2, 2), 1, erase=False, opacity=100, color='#ff0000')
        self.assertEqual(document.layer.pixels.getpixel((2, 2))[3], 255)
        self.assertEqual(document.layer.pixels.getpixel((0, 0))[3], 255)
        with self.assertRaisesRegex(ValueError, 'posizione'):
            document.move(1, 0)
        with self.assertRaisesRegex(ValueError, 'posizione'):
            document.transform_layers([0], 'flip_horizontal')

    def test_alpha_lock_prevents_moving_selected_pixels_and_transforming_layer(self):
        document = Document(Image.new('RGBA', (4, 4), (80, 90, 100, 255)))
        document.layer.lock_alpha = True
        original = document.layer.pixels.tobytes()

        with self.assertRaisesRegex(ValueError, 'bloccato'):
            document.move_selected_pixels(1, 0, Image.new('L', (4, 4), 255), (0, 0),
                                          document.layer.pixels, (0, 0))
        with self.assertRaisesRegex(ValueError, 'bloccato'):
            document.transform_layers([0], 'flip_horizontal')
        self.assertEqual(document.layer.pixels.tobytes(), original)

    def test_layer_options_round_trip_and_old_projects_get_defaults(self):
        document = Document(Image.new('RGBA', (2, 2), (25, 30, 40, 255)))
        document.layer.blend_mode = 'screen'
        document.layer.lock_pixels = True
        document.layer.lock_alpha = True
        document.layer.lock_position = True
        document.layer.group_id = 'g1'
        document.layer.group_name = 'Gruppo'
        document.layer.clipped_to_below = True

        with tempfile.TemporaryDirectory() as folder:
            current = Path(folder) / 'current.aahc'
            document.save(current)
            loaded, _ = Document.load(current)
            self.assertEqual(loaded.layer.blend_mode, 'screen')
            self.assertTrue(loaded.layer.lock_pixels)
            self.assertTrue(loaded.layer.lock_alpha)
            self.assertTrue(loaded.layer.lock_position)
            self.assertEqual(loaded.layer.group_name, 'Gruppo')
            self.assertTrue(loaded.layer.clipped_to_below)

            legacy = Path(folder) / 'legacy.aahc'
            with zipfile.ZipFile(current) as source, zipfile.ZipFile(legacy, 'w', zipfile.ZIP_DEFLATED) as target:
                for name in source.namelist():
                    data = source.read(name)
                    if name == 'project.json':
                        metadata = json.loads(data)
                        for item in metadata['layers']:
                            for key in ('blend_mode', 'lock_pixels', 'lock_alpha', 'lock_position',
                                        'group_id', 'group_name', 'group_visible', 'clipped_to_below'):
                                item.pop(key, None)
                        data = json.dumps(metadata).encode('utf-8')
                    target.writestr(name, data)
            old, _ = Document.load(legacy)
            self.assertEqual(old.layer.blend_mode, 'normal')
            self.assertFalse(old.layer.lock_pixels)
            self.assertFalse(old.layer.lock_alpha)
            self.assertFalse(old.layer.lock_position)
            self.assertFalse(old.layer.group_id)
            self.assertFalse(old.layer.clipped_to_below)


if __name__ == '__main__':
    unittest.main()
