import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from advanced_editing import _render_pin_warp
from puppet_mesh import make_warp_map


class PuppetWarpThreadTests(unittest.TestCase):
    def test_parallel_final_warp_matches_single_threaded_pixels(self):
        height = width = 512
        y, x = np.mgrid[:height, :width]
        rgba = np.empty((height, width, 4), dtype=np.uint8)
        rgba[:, :, 0] = (x * 3 + y) % 256
        rgba[:, :, 1] = (y * 5 + x) % 256
        rgba[:, :, 2] = (x + y * 7) % 256
        distance = np.sqrt(((x - 256) / 150) ** 2 + ((y - 256) / 210) ** 2)
        rgba[:, :, 3] = np.clip((1.02 - distance) * 1200, 0, 255).astype(np.uint8)
        image = Image.fromarray(rgba)
        pins = ((150, 180), (360, 180), (256, 300), (180, 390), (330, 390))
        targets = ((140, 165), (374, 165), (265, 300), (176, 400), (340, 400))
        warp_map = make_warp_map(image.size, pins, targets)

        sequential = _render_pin_warp(image, warp_map, max_workers=1)
        parallel = _render_pin_warp(image, warp_map, max_workers=4)
        with patch('os.cpu_count', return_value=4):
            automatic = _render_pin_warp(image, warp_map)

        np.testing.assert_array_equal(np.asarray(parallel), np.asarray(sequential))
        np.testing.assert_array_equal(np.asarray(automatic), np.asarray(sequential))


if __name__ == '__main__':
    unittest.main()
