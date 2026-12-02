import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PIL import Image

from app import (Studio, selection_bitmap_tile_boxes, selection_bitmap_xbm_data,
                 selection_outline_values)


class SelectionOutlineSamplingTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(73)
        self.selection = Image.fromarray(rng.integers(0, 256, (96, 128), dtype=np.uint8))

    def old_sampling(self, box, outline_size, fast_zoom):
        source_size = (box[2] - box[0], box[3] - box[1])
        integer_nearest_scale = all(
            min(source, target) > 0 and max(source, target) % min(source, target) == 0
            for source, target in zip(source_size, outline_size)
        )
        if integer_nearest_scale:
            return np.asarray(self.selection.transform(
                outline_size, Image.Transform.EXTENT, box, resample=Image.Resampling.NEAREST,
            ))
        if fast_zoom and outline_size != source_size:
            return np.asarray(self.selection.transform(
                outline_size, Image.Transform.EXTENT, box, resample=Image.Resampling.NEAREST,
            ))
        return np.asarray(self.selection.crop(box).resize(outline_size, Image.Resampling.NEAREST))

    def test_one_to_one_outline_uses_crop_without_transform_and_matches_old_pixels(self):
        box = (7, 11, 119, 83)
        outline_size = (box[2] - box[0], box[3] - box[1])
        expected = self.old_sampling(box, outline_size, fast_zoom=False)
        with patch.object(Image.Image, 'transform', side_effect=AssertionError('unexpected resize')):
            actual = selection_outline_values(self.selection, box, outline_size, fast_zoom=False)
        self.assertTrue(np.array_equal(actual, expected))

    def test_other_outline_sampling_modes_match_the_existing_pipeline(self):
        cases = [
            ((4, 6, 100, 78), (48, 36), False),
            ((7, 11, 119, 83), (85, 54), False),
            ((0, 0, 128, 96), (120, 90), True),
        ]
        for box, outline_size, fast_zoom in cases:
            with self.subTest(box=box, outline_size=outline_size, fast_zoom=fast_zoom):
                expected = self.old_sampling(box, outline_size, fast_zoom)
                actual = selection_outline_values(self.selection, box, outline_size, fast_zoom)
                self.assertTrue(np.array_equal(actual, expected))

    def test_dense_animated_outline_reuses_two_complementary_bitmap_phases(self):
        created = []

        class FakeBitmap:
            def __init__(self, *, foreground, **kwargs):
                self.foreground = foreground
                self.configurations = []
                created.append(self)

            def configure(self, **options):
                self.configurations.append(options)
                self.foreground = options['foreground']

        class FakeCanvas:
            def find_withtag(self, tag):
                return ()

            def delete(self, *args):
                return None

            def type(self, *args):
                return ''

        studio = Studio.__new__(Studio)
        studio.ants_vector_mode = False
        studio.ants_bitmap_mode = True
        studio.ants_band_edges = None
        studio.ants_zero_edges = None
        studio.ants_boundary = np.full((32, 32), 255, dtype=np.uint8)
        studio.ants_pattern = (np.indices((32, 32)).sum(axis=0) & 7).astype(np.uint8)
        studio.ants_frames = {}
        studio.canvas = FakeCanvas()
        studio.root = object()
        studio.ants_phase = 0

        with patch('app.tk.BitmapImage', side_effect=lambda **kwargs: FakeBitmap(**kwargs)):
            for phase in range(9):
                studio.ants_phase = phase
                studio.update_selection_animation()

        self.assertEqual(len(created), 4)
        self.assertEqual([item.foreground for item in created], ['white', 'black'] * 2)
        self.assertTrue(all(not item.configurations for item in created))
        self.assertIs(studio.ants_photo, studio.ants_frames[0])

    def test_direct_xbm_data_preserves_odd_width_bitmap_pixels(self):
        mask = np.array([
            [1, 0, 1, 1, 0, 0, 0, 1, 1],
            [0, 1, 0, 0, 1, 1, 0, 0, 1],
            [1, 1, 1, 0, 0, 1, 0, 1, 0],
        ], dtype=np.uint8)

        bitmap = Image.open(BytesIO(selection_bitmap_xbm_data(mask).encode('ascii'))).convert('L')

        self.assertTrue(np.array_equal(np.asarray(bitmap) > 0, mask.astype(bool)))

    def test_bitmap_tiles_cover_a_dense_viewport_once_without_gaps(self):
        width, height = 878, 585
        boxes = selection_bitmap_tile_boxes(width, height)
        coverage = np.zeros((height, width), dtype=np.uint8)
        for x0, y0, x1, y1 in boxes:
            self.assertLessEqual(x1 - x0, 320)
            self.assertLessEqual(y1 - y0, 160)
            coverage[y0:y1, x0:x1] += 1
        self.assertEqual(len(boxes), 12)
        self.assertTrue(np.all(coverage == 1))

    def test_dense_bitmap_upload_yields_one_tile_per_tk_idle_callback(self):
        class FakeRoot:
            def __init__(self):
                self.jobs = {};self.next_id = 0

            def after_idle(self, callback):
                self.next_id += 1;self.jobs[self.next_id] = callback
                return self.next_id

            def after_cancel(self, job_id):
                self.jobs.pop(job_id, None)

            def run_next(self):
                job_id = next(iter(self.jobs));callback = self.jobs.pop(job_id)
                callback()

        class FakeCanvas:
            def __init__(self):
                self.items = {};self.next_id = 0

            def create_image(self, x, y, **options):
                self.next_id += 1;self.items[self.next_id] = [x, y, options]
                return self.next_id

            def coords(self, item_id, x, y):
                self.items[item_id][:2] = [x, y]

            def itemconfigure(self, item_id, **options):
                self.items[item_id][2].update(options)

        class FakeBitmap:
            def __init__(self, **options):
                self.options = options

        studio = Studio.__new__(Studio)
        studio.root = FakeRoot();studio.canvas = FakeCanvas()
        studio.ants_vector_mode = False;studio.ants_tile_mode = True
        studio.ants_boundary = np.ones((585, 878), dtype=np.uint8)
        rows, columns = np.indices(studio.ants_boundary.shape)
        studio.ants_pattern = ((rows + columns) & 7).astype(np.uint8)
        studio.ants_phase = 0;studio.ants_frames = {};studio.ants_origin = (12, 17)
        studio.ants_tile_boxes = selection_bitmap_tile_boxes(878, 585)
        studio.ants_tile_items = [];studio.ants_tile_generation = 1
        studio.ants_tile_after = None;studio.ants_tile_build = None
        created = []

        def make_bitmap(**options):
            created.append(FakeBitmap(**options))
            return created[-1]

        with patch('app.tk.BitmapImage', side_effect=make_bitmap):
            studio.update_selection_animation()
            self.assertEqual(len(created), 0)
            max_uploads_in_callback = 0
            while studio.root.jobs:
                before = len(created)
                studio.root.run_next()
                max_uploads_in_callback = max(max_uploads_in_callback, len(created) - before)

        self.assertEqual(max_uploads_in_callback, 2)
        self.assertEqual(len(created), 24)
        self.assertEqual(len(studio.ants_frames[0]), 12)
        self.assertEqual(len(studio.canvas.items), 24)
        self.assertTrue(all(item[0] >= 12 and item[1] >= 17 for item in studio.canvas.items.values()))
        white_result = np.zeros_like(studio.ants_boundary, dtype=bool)
        black_result = np.zeros_like(studio.ants_boundary, dtype=bool)
        for white, white_x, white_y, black, black_x, black_y in studio.ants_frames[0]:
            for photo, x, y, result in ((white, white_x, white_y, white_result),
                                       (black, black_x, black_y, black_result)):
                pixels = np.asarray(Image.open(BytesIO(photo.options['data'].encode('ascii'))).convert('L')) > 0
                result[y:y+pixels.shape[0], x:x+pixels.shape[1]] |= pixels
        expected_white = (studio.ants_pattern % 8) < 4
        expected_white &= studio.ants_boundary > 0
        expected_black = (studio.ants_boundary > 0) & ~expected_white
        self.assertTrue(np.array_equal(white_result, expected_white))
        self.assertTrue(np.array_equal(black_result, expected_black))

    def test_pending_dense_bitmap_tiles_are_ignored_after_outline_changes(self):
        class FakeRoot:
            def __init__(self):self.jobs = {};self.next_id = 0
            def after_idle(self, callback):
                self.next_id += 1;self.jobs[self.next_id] = callback
                return self.next_id
            def after_cancel(self, job_id):self.jobs.pop(job_id, None)

        class FakeCanvas:
            def create_image(self, *_args, **_kwargs):raise AssertionError('obsolete callback drew a tile')

        class FakeBitmap:
            def __init__(self, **_options):pass

        studio = Studio.__new__(Studio)
        studio.root = FakeRoot();studio.canvas = FakeCanvas()
        studio.ants_vector_mode = False;studio.ants_tile_mode = True
        studio.ants_boundary = np.ones((20, 20), dtype=np.uint8)
        studio.ants_pattern = np.zeros((20, 20), dtype=np.uint8)
        studio.ants_phase = 0;studio.ants_frames = {};studio.ants_origin = (0, 0)
        studio.ants_tile_boxes = selection_bitmap_tile_boxes(20, 20)
        studio.ants_tile_items = [];studio.ants_tile_generation = 1
        studio.ants_tile_after = None;studio.ants_tile_build = None
        with patch('app.tk.BitmapImage', side_effect=lambda **options: FakeBitmap(**options)):
            studio.update_selection_animation()
            stale_callback = next(iter(studio.root.jobs.values()))
            studio.cancel_selection_bitmap_jobs()
            stale_callback()
        self.assertEqual(studio.root.jobs, {})

    def test_dense_bitmap_outline_does_not_retain_unused_rgba_and_coverage_buffers(self):
        rng = np.random.default_rng(91)
        selection = Image.fromarray((rng.random((480, 640)) > 0.5).astype(np.uint8) * 255)
        studio = Studio.__new__(Studio)
        studio.doc = SimpleNamespace(selection=selection, selection_revision=1, size=selection.size)
        studio.preview_selection = type('Var', (), {'get': lambda self: False})()
        studio.show_delete_area = type('Var', (), {'get': lambda self: False})()
        studio.zoom_preview_timer = None
        studio.wand_stroke = None
        studio.scale = 1.0
        studio.ox = studio.oy = 0
        studio.selection_animation = type('Var', (), {'get': lambda self: True})()
        studio.selection_outline_cache = []
        studio.selection_vector_cache = None
        studio.ants_vector_mode = False
        studio.ants_vector_items = []
        studio.ants_vector_contours = ()
        studio.canvas = type('Canvas', (), {
            'delete': lambda self, *args: None,
            'type': lambda self, *args: '',
        })()
        studio.delete_colors_opaque = type('Var', (), {'get': lambda self: False})()

        studio.draw_selection_outline((0, 0, 640, 480), (640, 480), place=False)

        self.assertTrue(studio.ants_bitmap_mode)
        self.assertIsNone(studio.ants_base)
        self.assertIsNone(studio.ants_delete_values)
        self.assertIsNone(studio.selection_outline_cache[-1][2][2])
        self.assertIsNone(studio.selection_outline_cache[-1][2][4])

    def test_dense_bitmap_outline_keeps_four_recent_viewports(self):
        rng = np.random.default_rng(17)
        selection = Image.fromarray((rng.random((480, 640)) > 0.5).astype(np.uint8) * 255)
        studio = Studio.__new__(Studio)
        studio.doc = SimpleNamespace(selection=selection, selection_revision=1, size=selection.size)
        studio.preview_selection = type('Var', (), {'get': lambda self: False})()
        studio.show_delete_area = type('Var', (), {'get': lambda self: False})()
        studio.zoom_preview_timer = None
        studio.wand_stroke = None
        studio.scale = 1.0
        studio.ox = studio.oy = 0
        studio.selection_animation = type('Var', (), {'get': lambda self: True})()
        studio.selection_outline_cache = []
        studio.selection_vector_cache = None
        studio.ants_vector_mode = False
        studio.ants_vector_items = []
        studio.ants_vector_contours = ()
        studio.canvas = type('Canvas', (), {
            'delete': lambda self, *args: None,
            'type': lambda self, *args: '',
        })()
        studio.delete_colors_opaque = type('Var', (), {'get': lambda self: False})()
        boxes = [
            (0, 0, 640, 480), (8, 0, 632, 480),
            (0, 8, 640, 472), (16, 8, 624, 472),
        ]

        for box in boxes:
            studio.draw_selection_outline(box, (640, 480), place=False)

        self.assertEqual(len(studio.selection_outline_cache), 4)
        self.assertEqual([entry[0][3] for entry in studio.selection_outline_cache], boxes)
        studio.draw_selection_outline(boxes[0], (640, 480), place=False)
        self.assertEqual(len(studio.selection_outline_cache), 4)
        self.assertEqual(studio.selection_outline_cache[-1][0][3], boxes[0])

if __name__ == '__main__':
    unittest.main()
