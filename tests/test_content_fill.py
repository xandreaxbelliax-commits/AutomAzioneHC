import unittest

import numpy as np

from content_fill import (
    _fit_patch_color,
    _is_thin_hole,
    auto_source_mask,
    photocraft_auto_source_mask,
    reconstruct,
)
from PIL import Image


class AutoSourceMaskTests(unittest.TestCase):
    def test_thin_hole_detection_uses_thickness_not_bbox_area(self):
        thin = np.zeros((96, 128), dtype=bool)
        thin[8:88, 63:65] = True
        broad = np.zeros_like(thin)
        broad[30:66, 45:83] = True

        self.assertTrue(_is_thin_hole(thin))
        self.assertFalse(_is_thin_hole(broad))

    def test_patch_color_fit_matches_local_brightness_without_exceeding_limits(self):
        source = np.full((9, 9, 3), 0.35, dtype=np.float32)
        target = np.full((9, 9, 3), 0.39, dtype=np.float32)
        known = np.ones((9, 9), dtype=bool)

        fitted = _fit_patch_color(source, target, known, "Predefinito")

        self.assertAlmostEqual(float(fitted.mean()), 0.39, delta=0.002)
        self.assertAlmostEqual(float(_fit_patch_color(source, target, known, "Nessuno").mean()), 0.35, delta=0.002)

    def test_patch_color_fit_leaves_identical_flat_patches_unchanged(self):
        source = np.full((7, 7, 3), 0.5, dtype=np.float32)
        known = np.ones((7, 7), dtype=bool)

        fitted = _fit_patch_color(source, source, known, "Predefinito")

        np.testing.assert_allclose(fitted, source, atol=1e-6)

    def test_contextual_color_adaptation_reduces_a_smooth_gradient_seam(self):
        height, width = 128, 160
        y, x = np.mgrid[:height, :width]
        truth = np.stack((60 + x, 80 + y, 110 + ((x + y) // 3)), axis=2).clip(0, 255).astype(np.uint8)
        damaged = truth.copy()
        mask = np.zeros((height, width), dtype=np.uint8)
        mask[44:84, 60:100] = 255
        damaged[mask > 0] = (245, 20, 20)
        image = Image.fromarray(np.concatenate((damaged, np.full((height, width, 1), 255, dtype=np.uint8)), axis=2))

        results = {}
        for adaptation in ("Nessuno", "Predefinito"):
            results[adaptation] = np.asarray(reconstruct(
                image, Image.fromarray(mask), engine="Riempimento contestuale",
                sampling="Rettangolare", patch=11, color_adaptation=adaptation,
            ))
        error = {
            level: float(np.abs(result[mask > 0, :3].astype(np.int16) - truth[mask > 0].astype(np.int16)).mean())
            for level, result in results.items()
        }

        self.assertLess(error["Predefinito"], error["Nessuno"] * 0.6)
        np.testing.assert_array_equal(results["Predefinito"][mask == 0], np.asarray(image)[mask == 0])

    def test_automatic_fill_uses_context_engine_for_long_thin_holes(self):
        height, width = 80, 180
        truth = np.zeros((height, width, 3), dtype=np.uint8)
        for x in range(width):
            truth[:, x] = (220, 220, 220) if x % 12 < 6 else (35, 35, 35)
        image = np.concatenate((truth.copy(), np.full((height, width, 1), 255, dtype=np.uint8)), axis=2)
        mask = np.zeros((height, width), dtype=np.uint8)
        mask[8:72, 84:86] = 255
        image[mask > 0, :3] = (240, 20, 20)

        result = np.asarray(reconstruct(
            Image.fromarray(image), Image.fromarray(mask), engine="Automatico",
            sampling="Rettangolare", patch=11,
        ))

        mae = np.abs(result[mask > 0, :3].astype(np.int16) - truth[mask > 0].astype(np.int16)).mean()
        self.assertLess(float(mae), 2.0)

    def test_auto_prefers_nearby_matching_context_and_excludes_distractor(self):
        image = np.zeros((120, 160, 3), dtype=np.uint8)
        image[:] = (55, 145, 75)
        image[:, 105:] = (210, 35, 45)
        hole = np.zeros(image.shape[:2], dtype=bool)
        hole[45:75, 35:65] = True
        valid = ~hole

        sources = auto_source_mask(image, hole, valid)

        self.assertEqual(sources.dtype, np.bool_)
        self.assertFalse(np.any(sources & hole))
        self.assertTrue(sources[45, 34])
        self.assertFalse(sources[60, 130])
        self.assertGreaterEqual(int(sources.sum()), 2 * int(hole.sum()))

    def test_photocraft_auto_cut_tracks_a_strong_boundary(self):
        image = np.zeros((120, 160, 3), dtype=np.uint8)
        image[:] = (55, 145, 75)
        image[:, 105:] = (210, 35, 45)
        hole = np.zeros(image.shape[:2], dtype=bool)
        hole[45:75, 35:65] = True
        valid = ~hole

        sources = photocraft_auto_source_mask(image, hole, valid)

        self.assertFalse(np.any(sources & hole))
        self.assertTrue(sources[45, 34])
        self.assertFalse(np.any(sources[:, 120:]))
        self.assertGreaterEqual(int(sources.sum()), 2 * int(hole.sum()))

    def test_custom_sampling_uses_only_user_allowed_donors(self):
        width, height = 96, 64
        image = np.zeros((height, width, 4), dtype=np.uint8)
        image[:, :48] = (220, 35, 30, 255)
        image[:, 48:] = (20, 50, 220, 255)
        mask = np.zeros((height, width), dtype=np.uint8)
        mask[24:40, 40:56] = 255
        source = np.zeros((height, width), dtype=np.uint8)
        source[:, :36] = 255

        result = np.asarray(reconstruct(
            Image.fromarray(image), Image.fromarray(mask), engine="PatchMatch",
            sampling="Personalizzata", source_mask=Image.fromarray(source), patch=5,
        ))

        filled = result[24:40, 40:56, :3].astype(np.int16)
        self.assertGreater(float(filled[:, :, 0].mean()), 180)
        self.assertLess(float(filled[:, :, 2].mean()), 80)
        np.testing.assert_array_equal(result[mask == 0], image[mask == 0])

    def test_custom_sampling_rejects_an_empty_donor_mask(self):
        image = Image.new("RGBA", (32, 24), (80, 120, 160, 255))
        mask = Image.new("L", image.size, 0)
        mask.paste(255, (10, 8, 22, 16))
        source = Image.new("L", image.size, 0)

        with self.assertRaisesRegex(ValueError, "area sorgente personalizzata"):
            reconstruct(image, mask, engine="PatchMatch", sampling="Personalizzata", source_mask=source)

    def test_no_opaque_donors_keeps_the_general_error(self):
        image = Image.new("RGBA", (32, 24), (80, 120, 160, 255))
        mask = Image.new("L", image.size, 255)

        with self.assertRaisesRegex(ValueError, "Serve una zona non selezionata e visibile"):
            reconstruct(image, mask, engine="Standard", sampling="Rettangolare")

    def test_custom_sampling_without_any_donor_keeps_the_general_error(self):
        image = Image.new("RGBA", (32, 24), (80, 120, 160, 255))
        mask = Image.new("L", image.size, 255)
        source = Image.new("L", image.size, 255)

        with self.assertRaisesRegex(ValueError, "Serve una zona non selezionata e visibile"):
            reconstruct(image, mask, engine="PatchMatch", sampling="Personalizzata", source_mask=source)

    def test_auto_falls_back_to_all_valid_sources_when_region_is_too_small(self):
        image = np.full((100, 100, 3), 128, dtype=np.uint8)
        hole = np.zeros((100, 100), dtype=bool)
        hole[40:60, 40:60] = True
        valid = np.zeros_like(hole)
        valid[20, 20:40] = True

        sources = auto_source_mask(image, hole, valid)

        np.testing.assert_array_equal(sources, valid & ~hole)

    def test_automatic_fill_keeps_repeating_bands_and_stripes(self):
        width, height = 600, 400
        truth = np.zeros((height, width, 3), dtype=np.uint8)
        for y in range(200):
            truth[y, :, :] = (120, 170, 230) if y % 40 < 10 else (60, 120, 200)
        for y in range(200, height):
            truth[y, :, :] = (40, 140, 60)
            truth[y, 20::40, :] = (80, 180, 90)
        image = np.concatenate((truth.copy(), np.full((height, width, 1), 255, dtype=np.uint8)), axis=2)
        image[160:240, 260:340, :3] = (220, 30, 30)
        mask = np.zeros((height, width), dtype=np.uint8)
        mask[150:250, 250:350] = 255

        result = np.asarray(reconstruct(Image.fromarray(image), Image.fromarray(mask), engine='Automatico', sampling='Auto', patch=11))

        mae = np.abs(result[150:250, 250:350, :3].astype(np.int16) - truth[150:250, 250:350].astype(np.int16)).mean()
        self.assertLess(float(mae), 1.0)
        np.testing.assert_array_equal(result[mask == 0], image[mask == 0])

    def test_contextual_fill_uses_non_donor_surroundings_to_align_repeating_pattern(self):
        height, width = 80, 180
        image = np.zeros((height, width, 4), dtype=np.uint8)
        for x in range(width):
            value = 220 if x % 12 < 6 else 35
            image[:, x, :3] = (value, value, value)
            image[:, x, 3] = 255
        truth = image.copy()
        mask = np.zeros((height, width), dtype=np.uint8)
        mask[20:60, 84:96] = 255
        image[mask > 0, :3] = (220, 28, 34)
        source = np.zeros((height, width), dtype=np.uint8)
        source[:, :48] = 255

        result = np.asarray(reconstruct(
            Image.fromarray(image), Image.fromarray(mask), engine="Riempimento contestuale",
            sampling="Personalizzata", source_mask=Image.fromarray(source), patch=7,
        ))

        filled = result[mask > 0, :3].astype(np.int16)
        expected = truth[mask > 0, :3].astype(np.int16)
        self.assertLess(float(np.abs(filled - expected).mean()), 5.0)
        np.testing.assert_array_equal(result[mask == 0], image[mask == 0])

    def test_contextual_fill_reads_context_but_copies_only_custom_donors(self):
        image = np.zeros((48, 96, 4), dtype=np.uint8)
        image[:, :24] = (40, 190, 70, 255)
        image[:, 24:48] = (220, 28, 34, 255)
        image[:, 48:] = (35, 65, 220, 255)
        mask = np.zeros((48, 96), dtype=np.uint8)
        mask[16:32, 40:48] = 255
        source = np.zeros((48, 96), dtype=np.uint8)
        source[:, :24] = 255

        result = np.asarray(reconstruct(
            Image.fromarray(image), Image.fromarray(mask), engine="Riempimento contestuale",
            sampling="Personalizzata", source_mask=Image.fromarray(source), patch=5,
        ))

        filled = result[mask > 0, :3].astype(np.int16)
        self.assertGreater(float(filled[:, 1].mean()), 170)
        self.assertLess(float(filled[:, 2].mean()), 100)
        np.testing.assert_array_equal(result[mask == 0], image[mask == 0])


if __name__ == '__main__':
    unittest.main()
