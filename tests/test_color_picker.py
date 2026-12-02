import unittest

import numpy as np

from color_picker import hsv_color_plane, hue_strip


class ColorPickerRasterTests(unittest.TestCase):
    def test_hsv_plane_corners_are_white_pure_hue_and_black(self):
        plane = np.asarray(hsv_color_plane(0.0, (5, 5)))
        self.assertEqual(tuple(plane[0, 0]), (255, 255, 255))
        self.assertEqual(tuple(plane[0, -1]), (255, 0, 0))
        self.assertEqual(tuple(plane[-1, 0]), (0, 0, 0))
        self.assertEqual(tuple(plane[-1, -1]), (0, 0, 0))

    def test_hue_strip_contains_red_at_both_ends(self):
        strip = np.asarray(hue_strip((2, 5)))
        self.assertEqual(tuple(strip[0, 0]), (255, 0, 0))
        self.assertEqual(tuple(strip[-1, 0]), (255, 0, 0))
        self.assertNotEqual(tuple(strip[1, 0]), tuple(strip[3, 0]))

    def test_picker_helpers_clamp_dimensions_to_one_pixel(self):
        self.assertEqual(hsv_color_plane(0.25, (0, 0)).size, (1, 1))
        self.assertEqual(hue_strip((0, 0)).size, (1, 1))


if __name__ == "__main__":
    unittest.main()
