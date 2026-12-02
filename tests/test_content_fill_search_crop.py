import unittest
from unittest.mock import patch

import cv2
import numpy as np

import content_fill
from content_fill import _contextual_fill_target


class ContextualFillSearchCropTests(unittest.TestCase):
    @staticmethod
    def _full_frame_reference_target(known, missing, radius):
        height, width = missing.shape
        frontier = missing & (cv2.dilate(np.uint8(known), np.ones((3, 3), np.uint8)) > 0)
        support = cv2.boxFilter(known.astype(np.float32), -1, (2 * radius + 1, 2 * radius + 1),
                                normalize=False)
        eligible = frontier.copy()
        eligible[:radius] = False
        eligible[-radius:] = False
        eligible[:, :radius] = False
        eligible[:, -radius:] = False
        if not eligible.any():
            return None
        y, x = np.unravel_index(np.where(eligible, support, -1).argmax(), eligible.shape)
        return int(y), int(x)

    def test_local_frontier_and_support_choose_the_same_target_as_full_frame(self):
        rng = np.random.default_rng(91)
        for height, width, radius in ((24, 28, 1), (51, 68, 2), (81, 89, 7)):
            for case in range(12):
                known = rng.random((height, width)) > 0.48
                missing = rng.random((height, width)) > 0.78
                known &= ~missing
                with self.subTest(size=(height, width), radius=radius, case=case):
                    self.assertEqual(
                        _contextual_fill_target(known, missing, radius),
                        self._full_frame_reference_target(known, missing, radius),
                    )

    def test_sparse_custom_donors_crop_match_search_without_changing_the_selected_patch(self):
        rng = np.random.default_rng(141)
        height, width = 64, 80
        rgb = rng.integers(0, 256, (height, width, 3), dtype=np.uint8)
        hole = np.zeros((height, width), dtype=bool)
        hole[32, 40] = True
        known = ~hole
        donors = np.zeros_like(hole)
        donors[10:22, 8:20] = True

        # Reproduce the full-frame match used before cropping to calculate the
        # expected donor candidate exactly, including the masked target pixel.
        radius = 1
        kernel = np.ones((3, 3), dtype=np.uint8)
        usable = cv2.erode(np.uint8(donors & known), kernel,
                           borderType=cv2.BORDER_CONSTANT, borderValue=0)
        template = rgb[31:34, 39:42].astype(np.float32)
        compare_mask = known[31:34, 39:42].astype(np.float32)
        reference_match = cv2.matchTemplate(rgb.astype(np.float32), template,
                                            cv2.TM_SQDIFF, mask=compare_mask)
        reference_match[usable[radius:height-radius, radius:width-radius] == 0] = np.inf
        source_y, source_x = np.unravel_index(reference_match.argmin(), reference_match.shape)
        expected = rgb[source_y + radius, source_x + radius].copy()

        original_match = cv2.matchTemplate
        haystack_shapes = []

        def record_search(haystack, needle, method, **kwargs):
            haystack_shapes.append(haystack.shape[:2])
            return original_match(haystack, needle, method, **kwargs)

        with patch.object(content_fill.cv2, 'matchTemplate', side_effect=record_search):
            result = content_fill.contextual_patch_fill(
                rgb, hole, known, donors, patch=3, color_adaptation='Nessuno',
            )

        np.testing.assert_array_equal(result[32, 40], expected)
        np.testing.assert_array_equal(result[~hole], rgb[~hole])
        self.assertEqual(len(haystack_shapes), 1)
        self.assertLess(haystack_shapes[0][0] * haystack_shapes[0][1], height * width // 4)


if __name__ == '__main__':
    unittest.main()
