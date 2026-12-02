import unittest

import numpy as np
from PIL import Image

from editor import Layer, layer_has_alpha_in_box


class LayerRegionTests(unittest.TestCase):
    def test_region_hit_matches_full_alpha_crop_for_random_boxes(self):
        rng = np.random.default_rng(20261124)
        alpha = np.where(rng.random((72, 96)) < 0.14,
                         rng.integers(1, 256, (72, 96), dtype=np.uint8), 0).astype(np.uint8)
        pixels = np.zeros((72, 96, 4), dtype=np.uint8)
        pixels[:, :, :3] = (80, 130, 210)
        pixels[:, :, 3] = alpha
        layer = Layer('Test', Image.fromarray(pixels, 'RGBA'))

        for _ in range(160):
            x0 = int(rng.integers(0, 95)); x1 = int(rng.integers(x0 + 1, 97))
            y0 = int(rng.integers(0, 71)); y1 = int(rng.integers(y0 + 1, 73))
            box = (x0, y0, x1, y1)
            expected = layer.pixels.getchannel('A').crop(box).getbbox() is not None
            self.assertEqual(layer_has_alpha_in_box(layer, box), expected, box)

    def test_empty_bounds_and_transparent_holes_do_not_count_as_hits(self):
        pixels = Image.new('RGBA', (20, 20), (0, 0, 0, 0))
        pixels.putpixel((2, 2), (255, 0, 0, 1))
        pixels.putpixel((17, 17), (0, 255, 0, 255))
        layer = Layer('Sparse', pixels)

        self.assertFalse(layer_has_alpha_in_box(layer, (8, 8, 12, 12)))
        self.assertFalse(layer_has_alpha_in_box(layer, (3, 3, 17, 17)))
        self.assertTrue(layer_has_alpha_in_box(layer, (17, 17, 18, 18)))

        transparent = Layer('Vuoto', Image.new('RGBA', (20, 20), (0, 0, 0, 0)))
        self.assertFalse(layer_has_alpha_in_box(transparent, (0, 0, 20, 20)))


if __name__ == '__main__':
    unittest.main()
