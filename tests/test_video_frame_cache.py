import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from app import Studio
from video_frame_cache import VideoFramePrefetchCache


class VideoFrameCacheTests(unittest.TestCase):
    def test_prefetch_decodes_off_thread_and_take_preserves_pixels(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'frame.png'
            expected = Image.new('RGBA', (8, 6), (40, 80, 120, 255))
            expected.save(path)
            worker_ids = []

            def load(source):
                worker_ids.append(threading.get_ident())
                with Image.open(source) as image:
                    return image.convert('RGBA')

            cache = VideoFramePrefetchCache(load, max_bytes=1024, max_entries=2)
            try:
                self.assertTrue(cache.prefetch(path))
                key = cache._path_key(path)
                with cache._condition:
                    self.assertTrue(cache._condition.wait_for(
                        lambda: key in cache._cache, timeout=2))
                actual = cache.take(path)
                self.assertIsNotNone(actual)
                self.assertEqual(actual.tobytes(), expected.tobytes())
                self.assertNotEqual(worker_ids, [threading.get_ident()])
                self.assertIsNone(cache.take(path), 'take consuma il frame dalla cache')
            finally:
                cache.close()


    def test_video_frame_loader_uses_prefetched_pixels_without_changing_them(self):
        pixels = Image.new('RGBA', (3, 2), (12, 34, 56, 255))
        source = Path('frame_00000002.png')
        project = Path('missing-frame.scontorno')
        requested = []

        class Cache:
            def take(self, path):
                self.path = path
                return pixels

        studio = Studio.__new__(Studio)
        studio.root = object()
        studio.busy = False
        studio.video_info = {'count': 2, 'folder': '.'}
        studio.video_current = 1
        studio.video_rows = []
        studio.video_results = {}
        studio.video_processed = SimpleNamespace(get=lambda: False)
        studio.video_frame_asset = lambda _index: (source, project, 'original', False)
        studio.video_frame_prefetch = Cache()
        studio.video_is_overlay = True
        studio.crop_rect = 'old crop'
        studio.crop_drag = 'old drag'
        studio.doc = None
        studio.ai_mask = object()
        studio.ai_layer = object()
        studio.auto_selection = True
        studio.preview_ai = SimpleNamespace(set=lambda _value: None)
        studio.lasso_points = [1]
        studio.lasso_history = [1]
        studio.closed_lasso = object()
        studio.layers_deselected = False
        studio.selected_layer_ids = set()
        studio.cached_revision = object()
        studio.refresh_layers = lambda: None
        studio.fit = lambda: None
        studio.stash_video_frame = lambda: None
        studio.prefetch_video_neighbor = lambda index, previous: requested.append((index, previous))
        studio.status = SimpleNamespace(set=lambda _message: None)

        with patch('app.load_image', side_effect=AssertionError('cache hit expected')):
            Studio.load_video_frame(studio, 2)

        self.assertIs(studio.doc.layer.pixels, pixels)
        self.assertEqual(studio.doc.layer.pixels.tobytes(), bytes((12, 34, 56, 255)) * 6)
        self.assertEqual(studio.video_current, 2)
        self.assertFalse(studio.video_is_overlay)
        self.assertIsNone(studio.ai_mask)
        self.assertEqual(studio.lasso_points, [])
        self.assertEqual(requested, [(2, 1)])

    def test_newer_request_discards_a_frame_already_being_decoded(self):
        with tempfile.TemporaryDirectory() as temporary:
            first = Path(temporary) / 'first.png'
            second = Path(temporary) / 'second.png'
            Image.new('RGB', (4, 4), 'red').save(first)
            Image.new('RGB', (4, 4), 'blue').save(second)
            started = threading.Event()
            release = threading.Event()

            def load(path):
                if Path(path) == first:
                    started.set()
                    self.assertTrue(release.wait(2))
                with Image.open(path) as image:
                    return image.convert('RGBA')

            cache = VideoFramePrefetchCache(load, max_bytes=1024, max_entries=2)
            try:
                cache.prefetch(first)
                self.assertTrue(started.wait(2))
                cache.prefetch(second)
                release.set()
                first_key = cache._path_key(first)
                second_key = cache._path_key(second)
                with cache._condition:
                    self.assertTrue(cache._condition.wait_for(
                        lambda: second_key in cache._cache, timeout=2))
                self.assertNotIn(first_key, cache._cache)
                self.assertEqual(cache.take(second).getpixel((0, 0)), (0, 0, 255, 255))
            finally:
                release.set()
                cache.close()

    def test_prefetch_cache_obeys_its_memory_budget(self):
        with tempfile.TemporaryDirectory() as temporary:
            paths = [Path(temporary) / f'{index}.png' for index in range(2)]
            for index, path in enumerate(paths):
                Image.new('RGBA', (4, 4), (index, 0, 0, 255)).save(path)

            def load(path):
                with Image.open(path) as image:
                    return image.convert('RGBA')

            cache = VideoFramePrefetchCache(
                load,
                max_bytes=64, max_entries=4)
            try:
                for path in paths:
                    cache.prefetch(path)
                    key = cache._path_key(path)
                    with cache._condition:
                        self.assertTrue(cache._condition.wait_for(
                            lambda: key in cache._cache, timeout=2))
                self.assertLessEqual(cache._cached_bytes, 64)
                self.assertEqual(len(cache._cache), 1)
                self.assertIsNone(cache.take(paths[0]))
                self.assertEqual(cache.take(paths[1]).getpixel((0, 0)), (1, 0, 0, 255))
            finally:
                cache.close()


if __name__ == '__main__':
    unittest.main()
