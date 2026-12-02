import unittest
from collections import OrderedDict
import queue
import threading
import time
from unittest.mock import patch

from PIL import Image

import animation_preview
from animation_preview import (AnimationPreview, _cached_background,
                               _position_frame, _prepare_preview_frame,
                               _resize_preview_image)


class AnimationBackgroundCacheTests(unittest.TestCase):
    def test_same_preview_background_is_created_once_and_reused(self):
        cache = OrderedDict()

        with patch("animation_preview.checkerboard", wraps=lambda size: Image.new("RGBA", size, "white")) as make:
            first = _cached_background(cache, (48, 32), "Trasparenza")
            second = _cached_background(cache, (48, 32), "Trasparenza")

        self.assertIs(first, second)
        make.assert_called_once_with((48, 32))

    def test_background_cache_separates_size_and_mode(self):
        cache = OrderedDict()
        checker = _cached_background(cache, (30, 20), "Trasparenza")
        dark = _cached_background(cache, (30, 20), "Fondo scuro")
        white = _cached_background(cache, (30, 20), "Bianco")
        other_size = _cached_background(cache, (31, 20), "Bianco")

        self.assertEqual(len(cache), 4)
        self.assertEqual(checker.size, (30, 20))
        self.assertEqual(dark.getpixel((0, 0)), (32, 32, 32, 255))
        self.assertEqual(white.getpixel((0, 0)), (255, 255, 255, 255))
        self.assertEqual(other_size.size, (31, 20))


class AnimationFrameDisplayTests(unittest.TestCase):
    def test_worker_skips_prefetch_after_a_newer_frame_request_arrives(self):
        started = threading.Event()
        release = threading.Event()
        loaded = []

        def loader(index):
            loaded.append(index)
            if index == 0:
                started.set()
                self.assertTrue(release.wait(2))
            return Image.new('RGB', (2, 2), (index, 0, 0))

        preview = AnimationPreview.__new__(AnimationPreview)
        preview.indices = [0, 1, 2]
        preview.loader = loader
        preview.requests = queue.Queue(maxsize=1)
        preview.results = queue.Queue()
        preview.stop = threading.Event()
        preview.token = 1
        preview.requests.put((1, 0, (2, 2), 'Fondo scuro', False))
        worker = threading.Thread(target=preview.worker, daemon=True)
        worker.start()

        self.assertTrue(started.wait(2))
        preview.token = 2
        preview.requests.put((2, 2, (2, 2), 'Fondo scuro', False))
        release.set()
        received = []
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and not any(item[0] == 2 for item in received):
            try:
                received.append(preview.results.get(timeout=.05))
            except queue.Empty:
                pass

        preview.stop.set()
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(loaded, [0, 2])
        self.assertEqual([item[0] for item in received], [1, 2])

    def test_cv2_warmup_failure_falls_back_without_breaking_playback(self):
        old_module = animation_preview._cv2_module
        old_ready = animation_preview._cv2_ready
        old_warmup_started = animation_preview._cv2_warmup_started
        animation_preview._cv2_module = None
        animation_preview._cv2_ready = threading.Event()
        animation_preview._cv2_warmup_started = True
        try:
            with patch('animation_preview.importlib.import_module', side_effect=OSError('DLL unavailable')):
                animation_preview._load_cv2()
            self.assertTrue(animation_preview._cv2_ready.is_set())
            self.assertEqual(animation_preview._preview_resampler(True), 'box')
        finally:
            animation_preview._cv2_module = old_module
            animation_preview._cv2_ready = old_ready
            animation_preview._cv2_warmup_started = old_warmup_started

    def test_same_size_frames_reuse_photoimage_and_canvas_item(self):
        class FakePhoto:
            def __init__(self, image, master):
                self.size = image.size
                self.pasted = []

            def width(self): return self.size[0]
            def height(self): return self.size[1]
            def paste(self, image): self.pasted.append(image)

        class FakeCanvas:
            def __init__(self): self.items = {}; self.created = 0
            def winfo_width(self): return 900
            def winfo_height(self): return 700
            def type(self, item): return 'image' if item in self.items else ''
            def create_image(self, x, y, **options):
                self.created += 1; self.items[self.created] = (x, y, options); return self.created
            def coords(self, item, x, y):
                _, _, options = self.items[item]; self.items[item] = (x, y, options)
            def itemconfigure(self, item, **options):
                x, y, current = self.items[item]; self.items[item] = (x, y, {**current, **options})

        preview = AnimationPreview.__new__(AnimationPreview)
        preview.window = object(); preview.canvas = FakeCanvas()
        preview.photo = None; preview.photo_mode = None; preview.canvas_item = None
        first = Image.new('RGBA', (320, 240), 'red')
        second = Image.new('RGBA', (320, 240), 'blue')
        resized = Image.new('RGBA', (200, 150), 'green')

        with patch('animation_preview.ImageTk.PhotoImage', side_effect=FakePhoto) as create_photo:
            preview.show_frame(first)
            first_photo = preview.photo
            preview.show_frame(second)
            self.assertIs(preview.photo, first_photo)
            self.assertEqual(first_photo.pasted, [second])
            self.assertEqual(preview.canvas.created, 1)
            preview.show_frame(resized)

        self.assertEqual(create_photo.call_count, 2)
        self.assertEqual(preview.canvas.created, 1)
        self.assertEqual(preview.photo.size, resized.size)
        self.assertEqual(preview.canvas.items[preview.canvas_item][2]['image'], preview.photo)

    def test_requests_mark_playback_as_fast_and_paused_steps_as_precise(self):
        class FakeVar:
            def get(self): return 'Fondo scuro'
        class FakeCanvas:
            def winfo_width(self): return 920
            def winfo_height(self): return 720
        class FakeWindow:
            def after_cancel(self, _identifier): pass

        preview = AnimationPreview.__new__(AnimationPreview)
        preview.closed = False; preview.next_id = None; preview.token = 0
        preview.position = 3; preview.started = 0; preview.canvas = FakeCanvas()
        preview.window = FakeWindow(); preview.background = FakeVar()
        preview.requests = queue.Queue(maxsize=1)
        preview.playing = True
        preview.request(); fast_request = preview.requests.get_nowait()
        preview.playing = False
        preview.request(); precise_request = preview.requests.get_nowait()

        self.assertEqual(fast_request[-1], True)
        self.assertEqual(precise_request[-1], False)
        self.assertEqual(fast_request[1:4], (3, (900, 700), 'Fondo scuro'))

    def test_rgb_preview_skips_background_composite(self):
        image = Image.new('RGB', (32, 24), (20, 80, 140))
        with patch('animation_preview._cached_background', side_effect=AssertionError('opaque frame needs no backdrop')):
            result = _prepare_preview_frame(image, (32, 24), 'Trasparenza', OrderedDict(), 'lanczos')
        self.assertIs(result, image)

    def test_paused_preview_keeps_lanczos_thumbnail_pixels(self):
        image = Image.new('RGB', (40, 20))
        for x in range(40):
            for y in range(20): image.putpixel((x, y), ((x * 11) % 256, (y * 17) % 256, 60))
        expected = image.copy(); expected.thumbnail((20, 20), Image.Resampling.LANCZOS)
        actual = _resize_preview_image(image.copy(), (20, 20), 'lanczos')
        self.assertEqual(actual.size, expected.size)
        self.assertEqual(actual.tobytes(), expected.tobytes())

    def test_fast_rgba_resize_avoids_color_fringe_from_transparent_pixels(self):
        image = Image.new('RGBA', (2, 1))
        image.putdata([(255, 0, 0, 255), (0, 0, 255, 0)])
        result = _resize_preview_image(image, (1, 1), 'area')
        red, green, blue, alpha = result.getpixel((0, 0))
        self.assertEqual(alpha, 128)
        self.assertGreater(red, 245)
        self.assertEqual(green, 0)
        self.assertEqual(blue, 0)

    def test_position_frame_reuses_full_sized_source_and_preserves_alpha_when_offset(self):
        source = Image.new('RGB', (4, 3), (7, 8, 9))
        self.assertIs(_position_frame(source, (4, 3), (0, 0)), source)
        shifted = Image.new('RGBA', (1, 1), (200, 30, 10, 128))
        result = _position_frame(shifted, (4, 3), (2, 1))
        self.assertEqual(result.getpixel((0, 0)), (0, 0, 0, 0))
        self.assertEqual(result.getpixel((2, 1)), (200, 30, 10, 128))


if __name__ == "__main__":
    unittest.main()
