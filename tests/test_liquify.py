import unittest

import numpy as np
from PIL import Image

from liquify import LiquifyField, blend_liquify_selection


class LiquifyFieldTests(unittest.TestCase):
    def test_empty_field_returns_identical_pixels(self):
        image = Image.new('RGBA', (32, 24), (17, 83, 194, 127))
        result = LiquifyField(image.size).render(image)
        self.assertEqual(np.asarray(result).tolist(), np.asarray(image).tolist())

    def test_push_moves_an_opaque_feature_in_stroke_direction(self):
        pixels = np.zeros((64, 96, 4), dtype=np.uint8)
        pixels[26:38, 30:42] = (255, 30, 20, 255)
        image = Image.fromarray(pixels)
        field = LiquifyField(image.size)
        field.add_stroke([(22, 32), (38, 32)], radius=16, strength=1.0)
        before = np.asarray(image)[:, :, 0].astype(np.float32)
        after = np.asarray(field.render(image))[:, :, 0].astype(np.float32)
        before_x = float((before * np.arange(96)[None, :]).sum() / before.sum())
        after_x = float((after * np.arange(96)[None, :]).sum() / after.sum())
        self.assertGreater(after_x, before_x + 2)

    def test_undo_last_stroke_restores_identity_and_redo_replays(self):
        image = Image.new('RGBA', (80, 52), (0, 0, 0, 0))
        pixels = np.asarray(image).copy()
        pixels[18:34, 26:42] = (40, 180, 80, 255)
        image = Image.fromarray(pixels)
        field = LiquifyField(image.size)
        field.add_stroke([(20, 26), (40, 26)], radius=14, strength=0.8)
        pushed = field.render(image)
        self.assertTrue(field.undo())
        np.testing.assert_array_equal(np.asarray(field.render(image)), np.asarray(image))
        field.redo()
        np.testing.assert_array_equal(np.asarray(field.render(image)), np.asarray(pushed))

    def test_reconstruct_reduces_a_local_warp_and_leaves_distant_nodes_unchanged(self):
        field = LiquifyField((100, 80), max_grid_nodes=10_000)
        field.add_stroke([(30, 40), (55, 40)], radius=18, strength=1.0)
        before = field.field.copy()
        field.add_stroke([(42, 40), (43, 40)], radius=10, strength=0.8, mode='reconstruct')
        after = field.field
        self.assertLess(float(np.linalg.norm(after[20, 21])), float(np.linalg.norm(before[20, 21])))
        np.testing.assert_array_equal(after[0, 0], before[0, 0])

    def test_reconstruct_on_an_identity_field_remains_identity(self):
        field = LiquifyField((40, 40))
        field.add_stroke([(10, 10), (20, 20)], radius=12, strength=1.0, mode='reconstruct')
        self.assertTrue(field.is_identity)

    def test_reconstruct_is_undoable_and_redoable(self):
        field = LiquifyField((80, 60))
        field.add_stroke([(15, 30), (45, 30)], radius=20, strength=0.9)
        before = field.field.copy()
        field.add_stroke([(28, 30), (32, 30)], radius=14, strength=0.7, mode='reconstruct')
        reconstructed = field.field.copy()
        self.assertFalse(np.array_equal(before, reconstructed))
        self.assertTrue(field.undo())
        np.testing.assert_array_equal(field.field, before)
        self.assertTrue(field.redo())
        np.testing.assert_array_equal(field.field, reconstructed)

    def test_twirl_modes_rotate_source_coordinates_in_opposite_directions(self):
        clockwise = LiquifyField((100, 80))
        counterclockwise = LiquifyField((100, 80))
        clockwise.add_stroke([(40, 40)], radius=30, strength=1, mode='twirl_cw')
        counterclockwise.add_stroke([(40, 40)], radius=30, strength=1, mode='twirl_ccw')
        self.assertLess(float(clockwise.field[20, 25, 1]), 0)
        self.assertGreater(float(counterclockwise.field[20, 25, 1]), 0)

    def test_pucker_and_bloat_move_source_coordinates_oppositely(self):
        pucker = LiquifyField((100, 80))
        bloat = LiquifyField((100, 80))
        pucker.add_stroke([(40, 40)], radius=30, strength=1, mode='pucker')
        bloat.add_stroke([(40, 40)], radius=30, strength=1, mode='bloat')
        self.assertGreater(float(pucker.field[20, 25, 0]), 0)
        self.assertLess(float(bloat.field[20, 25, 0]), 0)

    def test_rate_controls_strength_of_liquify_brush_modes(self):
        slow = LiquifyField((100, 80))
        fast = LiquifyField((100, 80))
        slow.add_stroke([(40, 40)], radius=30, strength=1, mode='bloat', rate=20)
        fast.add_stroke([(40, 40)], radius=30, strength=1, mode='bloat', rate=100)
        self.assertGreater(abs(float(fast.field[20, 25, 0])),
                           abs(float(slow.field[20, 25, 0])))

    def test_liquify_stroke_legacy_four_tuple_defaults_to_rate_80(self):
        field = LiquifyField((80, 60))
        field.add_stroke([(15, 30), (40, 30)], 20, 0.8, 'push')
        recorded = field.strokes[-1]
        replay = LiquifyField((80, 60))
        replay._apply_stroke(recorded[:4])
        np.testing.assert_array_equal(field.field, replay.field)

    def test_full_resolution_field_can_be_replayed_from_recorded_strokes(self):
        size = (128, 96)
        strokes = [
            (((30, 42), (82, 46)), 24, 0.8, 'push', 80),
            (((55, 44),), 18, 0.7, 'twirl_cw', 35),
            (((70, 44),), 16, 0.6, 'reconstruct', 90),
        ]
        direct = LiquifyField(size)
        for points, radius, strength, mode, rate in strokes:
            direct.add_stroke(points, radius, strength, mode=mode, rate=rate)
        replay = LiquifyField.from_strokes(size, strokes)
        np.testing.assert_array_equal(replay.field, direct.field)

    def test_liquify_preview_field_can_use_a_coarser_grid(self):
        full = LiquifyField((4000, 3000))
        preview = LiquifyField((4000, 3000), max_grid_nodes=350_000)
        self.assertEqual(full.step, 2)
        self.assertGreater(preview.step, full.step)
        self.assertLessEqual(preview.field.shape[0] * preview.field.shape[1], 350_000)

    def test_smooth_reduces_local_field_variation_without_touching_far_nodes(self):
        field = LiquifyField((100, 80), max_grid_nodes=10_000)
        field.add_stroke([(22, 36), (62, 42)], radius=18, strength=1)
        before = field.field.copy()
        field.add_stroke([(40, 40)], radius=16, strength=1, mode='smooth')
        self.assertFalse(np.array_equal(before, field.field))
        np.testing.assert_array_equal(field.field[0, 0], before[0, 0])

    def test_all_local_liquify_modes_are_replayable(self):
        for mode in ('reconstruct', 'smooth', 'twirl_cw', 'twirl_ccw', 'pucker', 'bloat'):
            with self.subTest(mode=mode):
                field = LiquifyField((64, 48))
                field.add_stroke([(20, 24), (42, 24)], radius=18, strength=0.8)
                before = field.field.copy()
                self.assertTrue(field.add_stroke([(30, 24)], radius=16, strength=0.7, mode=mode))
                changed = field.field.copy()
                self.assertTrue(field.undo())
                np.testing.assert_array_equal(field.field, before)
                self.assertTrue(field.redo())
                np.testing.assert_array_equal(field.field, changed)

    def test_remapping_keeps_transparent_rgb_clean(self):
        pixels = np.zeros((48, 48, 4), dtype=np.uint8)
        pixels[:, :, :3] = (255, 0, 0)  # hidden RGB under fully transparent pixels
        pixels[12:36, 12:36] = (30, 100, 240, 255)
        image = Image.fromarray(pixels)
        field = LiquifyField(image.size)
        field.add_stroke([(14, 24), (28, 24)], radius=13, strength=0.75)
        result = np.asarray(field.render(image))
        self.assertTrue(np.all(result[result[:, :, 3] == 0, :3] == 0))

    def test_preview_resamples_the_field_in_document_coordinates(self):
        pixels = np.zeros((80, 120, 4), dtype=np.uint8)
        pixels[30:50, 48:68] = (240, 220, 20, 255)
        image = Image.fromarray(pixels)
        field = LiquifyField(image.size)
        field.add_stroke([(38, 40), (58, 40)], radius=20, strength=0.8)
        preview = field.render_preview(image, max_side=60)
        self.assertEqual(preview.size, (60, 40))
        before = np.asarray(image.resize(preview.size, Image.Resampling.BILINEAR))[:, :, 0]
        after = np.asarray(preview)[:, :, 0]
        before_x = float((before * np.arange(60)[None, :]).sum() / before.sum())
        after_x = float((after * np.arange(60)[None, :]).sum() / after.sum())
        self.assertGreater(after_x, before_x + 1)

    def test_selection_compositing_preserves_unselected_pixels_and_soft_edges(self):
        original = Image.new('RGBA', (4, 2), (20, 40, 60, 255))
        warped = Image.new('RGBA', (4, 2), (220, 200, 180, 255))
        mask = Image.new('L', (4, 2), 0)
        mask.putpixel((1, 0), 128)
        mask.putpixel((2, 0), 255)
        result = blend_liquify_selection(original, warped, mask)
        self.assertEqual(result.getpixel((0, 0)), original.getpixel((0, 0)))
        self.assertEqual(result.getpixel((2, 0)), warped.getpixel((2, 0)))
        self.assertEqual(result.getpixel((1, 0)), (120, 120, 120, 255))


if __name__ == '__main__':
    unittest.main()
