import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

from editor import Document, Layer, _magic_component_mask


def full_reference(pixels, point, lower, upper):
    x, y = point
    matches = cv2.inRange(pixels, lower, upper)
    flood = np.zeros((pixels.shape[0] + 2, pixels.shape[1] + 2), dtype=np.uint8)
    cv2.floodFill(matches, flood, (x, y), 0,
                  flags=4 | cv2.FLOODFILL_MASK_ONLY | (255 << 8))
    full = Image.fromarray(flood[1:-1, 1:-1].copy())
    bounds = full.getbbox()
    return (full.crop(bounds) if bounds else Image.new('L', (0, 0))), bounds


class MagicMaskTests(unittest.TestCase):
    def assert_cropped_matches_reference(self, pixels, point, lower, upper):
        expected, expected_bounds = full_reference(pixels, point, lower, upper)
        actual, actual_bounds = _magic_component_mask(
            pixels, *point, lower, upper, return_bounds=True, cropped=True)
        self.assertEqual(actual_bounds, expected_bounds)
        self.assertEqual(actual.size, expected.size)
        np.testing.assert_array_equal(np.asarray(actual), np.asarray(expected))

    def test_local_component_returns_only_its_exact_bounds(self):
        pixels = np.zeros((180, 240, 4), dtype=np.uint8)
        pixels[:, :, 3] = 255
        pixels[60:110, 80:150, :3] = (120, 90, 45)
        pixels[62:65, 82:86, :3] = (135, 95, 50)
        lower = (115, 85, 40, 1); upper = (125, 95, 50, 255)
        self.assert_cropped_matches_reference(pixels, (100, 80), lower, upper)

    def test_full_canvas_component_and_single_pixel_are_exact(self):
        pixels = np.zeros((96, 128, 4), dtype=np.uint8)
        pixels[:, :, :] = (200, 200, 200, 255)
        self.assert_cropped_matches_reference(pixels, (0, 0), (190, 190, 190, 1), (210, 210, 210, 255))
        pixels[:, :, :3] = (0, 0, 0)
        pixels[45, 70] = (17, 34, 51, 255)
        self.assert_cropped_matches_reference(pixels, (70, 45), (17, 34, 51, 1), (17, 34, 51, 255))

    def test_long_thin_components_expand_only_in_the_direction_they_continue(self):
        horizontal = np.zeros((520, 1800, 4), dtype=np.uint8)
        horizontal[:, :, 3] = 255
        horizontal[235:285, 240:1560, :3] = (120, 90, 45)
        self.assert_cropped_matches_reference(horizontal, (300, 250),
                                              (115, 85, 40, 1), (125, 95, 50, 255))

        vertical = np.zeros((1800, 520, 4), dtype=np.uint8)
        vertical[:, :, 3] = 255
        vertical[240:1560, 235:285, :3] = (120, 90, 45)
        self.assert_cropped_matches_reference(vertical, (250, 300),
                                              (115, 85, 40, 1), (125, 95, 50, 255))

    def test_dense_disconnected_matches_do_not_trigger_full_canvas_scan(self):
        pixels = np.zeros((240, 320, 4), dtype=np.uint8)
        pixels[:, :, 3] = 255
        pixels[::3, ::3, :3] = (100, 120, 140)
        lower = (100, 120, 140, 1); upper = (100, 120, 140, 255)
        expected, expected_bounds = full_reference(pixels, (0, 0), lower, upper)

        with patch.object(cv2, 'inRange', wraps=cv2.inRange) as in_range:
            actual, actual_bounds = _magic_component_mask(
                pixels, 0, 0, lower, upper, return_bounds=True, cropped=True)

        self.assertEqual(actual_bounds, expected_bounds)
        np.testing.assert_array_equal(np.asarray(actual), np.asarray(expected.crop(expected_bounds)))
        self.assertTrue(in_range.call_args_list)
        processed_areas = [call.args[0].shape[0] * call.args[0].shape[1]
                           for call in in_range.call_args_list]
        self.assertLess(max(processed_areas), pixels.shape[0] * pixels.shape[1])

    def test_magic_selection_keeps_a_full_size_mask_and_undo(self):
        pixels = Image.new('RGBA', (80, 60), (0, 0, 0, 255))
        for y in range(10, 35):
            for x in range(15, 40):
                pixels.putpixel((x, y), (120, 90, 45, 255))
        document = Document(pixels)

        document.magic_selection((20, 20), tolerance=0, contiguous=True, mode='replace')

        self.assertEqual(document.selection.size, document.size)
        self.assertEqual(document.selection.getbbox(), (15, 10, 40, 35))
        document.undo()
        self.assertIsNone(document.selection)

    def test_clicking_visible_background_through_transparent_layer_uses_composite_color(self):
        background = Image.new('RGBA', (120, 90), (255, 255, 255, 255))
        for y in range(18, 72):
            for x in range(38, 82):
                background.putpixel((x, y), (25, 25, 30, 255))
        document = Document(background)
        overlay = Image.new('RGBA', (24, 16), (0, 0, 0, 0))
        overlay.putpixel((6, 6), (20, 140, 210, 255))
        document.layers.append(Layer('Livello trasparente spostato', overlay, 44, 24))
        document.active = 1

        visible = np.asarray(document.composite())
        self.assertEqual(tuple(visible[5, 5]), (255, 255, 255, 255))
        document.magic_selection((5, 5), tolerance=32, contiguous=True, mode='replace')

        selection = np.asarray(document.selection)
        dark_content = visible[:, :, :3].mean(axis=2) < 90
        self.assertGreater(int(np.count_nonzero(selection)), 0)
        self.assertEqual(int(np.count_nonzero((selection > 0) & dark_content)), 0)

    def test_cropped_masks_preserve_add_subtract_and_checkpoint_results(self):
        pixels = Image.new('RGBA', (80, 60), (0, 0, 0, 255))
        for y in range(10, 30):
            for x in range(12, 32): pixels.putpixel((x, y), (120, 90, 45, 255))
        for y in range(35, 55):
            for x in range(45, 65): pixels.putpixel((x, y), (30, 170, 210, 255))
        document = Document(pixels)

        document.magic_selection((15, 15), tolerance=0, mode='replace', checkpoint=True)
        first = document.selection.copy()
        document.magic_selection((48, 40), tolerance=0, mode='add', checkpoint=True)
        union = document.selection.copy()
        self.assertEqual(union.getpixel((20, 20)), 255)
        self.assertEqual(union.getpixel((50, 45)), 255)

        document.undo()
        np.testing.assert_array_equal(np.asarray(document.selection), np.asarray(first))
        document.magic_selection((48, 40), tolerance=0, mode='add', checkpoint=False)
        document.magic_selection((25, 20), tolerance=0, mode='subtract', checkpoint=False)
        self.assertEqual(document.selection.getpixel((20, 20)), 0)
        self.assertEqual(document.selection.getpixel((50, 45)), 255)


if __name__ == '__main__':
    unittest.main()
