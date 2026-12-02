import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

from magnetic_lasso import _edge_strength, magnetic_trace


def reference_edge_strength(pixels, color_threshold, opacity_threshold, use_color, use_opacity):
    pixels = pixels.astype(np.int32)
    alpha = pixels[:, :, 3]
    rgb = pixels[:, :, :3]
    color_change = np.zeros(alpha.shape, dtype=np.uint8)
    alpha_change = np.zeros_like(color_change)
    if use_color:
        visible_x = (alpha[:, 1:] > 0) & (alpha[:, :-1] > 0)
        visible_y = (alpha[1:] > 0) & (alpha[:-1] > 0)
        color_change[:, 1:] = np.where(
            visible_x, np.max(np.abs(rgb[:, 1:] - rgb[:, :-1]), axis=2), 0)
        color_change[1:] = np.maximum(
            color_change[1:],
            np.where(visible_y, np.max(np.abs(rgb[1:] - rgb[:-1]), axis=2), 0))
    if use_opacity:
        alpha_change[:, 1:] = np.abs(alpha[:, 1:] - alpha[:, :-1])
        alpha_change[1:] = np.maximum(
            alpha_change[1:], np.abs(alpha[1:] - alpha[:-1]))
    color_edges = (color_change > 0) & (color_change >= color_threshold) & bool(use_color)
    alpha_edges = (alpha_change > 0) & (alpha_change >= opacity_threshold) & bool(use_opacity)
    return np.maximum(np.where(color_edges, color_change, 0),
                      np.where(alpha_edges, alpha_change, 0)).astype(np.uint8)


class MagneticLassoEdgeTests(unittest.TestCase):
    def test_opencv_edge_map_matches_previous_pixel_math(self):
        rng = np.random.default_rng(401)
        pixels = rng.integers(0, 256, (51, 73, 4), dtype=np.uint8)
        cases = ((12, 5, True, True), (40, 20, True, False),
                 (0, 80, False, True), (12, 5, False, False))

        for color_threshold, opacity_threshold, use_color, use_opacity in cases:
            with self.subTest(color=use_color, opacity=use_opacity):
                expected = reference_edge_strength(
                    pixels, color_threshold, opacity_threshold, use_color, use_opacity)
                actual = _edge_strength(
                    pixels, color_threshold, opacity_threshold, use_color, use_opacity)
                np.testing.assert_array_equal(actual, expected)

    def test_numpy_fallback_matches_previous_pixel_math(self):
        rng = np.random.default_rng(902)
        pixels = rng.integers(0, 256, (29, 43, 4), dtype=np.uint8)
        expected = reference_edge_strength(pixels, 18, 42, True, True)
        with patch.dict('sys.modules', {'cv2': None}):
            actual = _edge_strength(pixels, 18, 42, True, True)
        np.testing.assert_array_equal(actual, expected)

    def test_live_path_is_identical_with_fast_edge_map(self):
        pixels = np.zeros((80, 80, 4), dtype=np.uint8)
        pixels[:, :, 3] = 255
        pixels[:, 40:, :3] = (240, 180, 90)
        image = Image.fromarray(pixels)
        with patch.dict('sys.modules', {'cv2': None}):
            expected = magnetic_trace(image, (0, 0), (42, 45), previous=(38, 20),
                                      radius=12, return_hit=True)
        actual = magnetic_trace(image, (0, 0), (42, 45), previous=(38, 20),
                                radius=12, return_hit=True)
        self.assertEqual(actual, expected)


if __name__ == '__main__':
    unittest.main()
