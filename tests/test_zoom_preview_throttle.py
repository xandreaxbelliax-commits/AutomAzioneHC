import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

from app import Studio, zoom_preview_due


class ZoomPreviewThrottleTests(unittest.TestCase):
    def test_first_preview_is_immediate_and_subsequent_updates_cap_near_30_fps(self):
        last_render = None
        rendered = []
        for event in range(120):
            now = event / 120
            if zoom_preview_due(last_render, now):
                rendered.append(now)
                last_render = now
        self.assertEqual(rendered[0], 0.0)
        self.assertGreaterEqual(len(rendered), 28)
        self.assertLessEqual(len(rendered), 31)

    def test_slow_wheel_events_each_get_a_preview(self):
        last_render = None
        rendered = 0
        for event in range(20):
            now = event / 20
            if zoom_preview_due(last_render, now):
                rendered += 1
                last_render = now
        self.assertEqual(rendered, 20)

    def test_preview_outside_cached_region_uses_partial_approximation(self):
        doc = SimpleNamespace(size=(100, 100), composition_revision=7)
        source_pixels = Image.new('RGBA', (50, 100), (220, 30, 40, 255))
        next_photo = SimpleNamespace(width=lambda: 100, height=lambda: 100, paste=Mock())
        studio = SimpleNamespace(
            doc=doc,
            zoom_preview_source=(source_pixels,
                                 (id(doc), 7, (0, 0, 50, 100), 'Trasparenza', True, ())),
            zoom_preview_last_render=0.0,
            zoom_preview_mode_signature=lambda: (),
            preview_ai=SimpleNamespace(get=lambda: False), ai_mask=None, ai_layer=None,
            adjustment_preview=None, free_transform_state=None, puppet=None,
            move_preview_active=False, paint_stroke=None, wand_stroke=None,
            layer_preview_timer=None, view=SimpleNamespace(get=lambda: 'Trasparenza'),
            background_cache=('Trasparenza', Image.new('RGBA', (100, 100), (244, 244, 244, 255))),
            photo=SimpleNamespace(width=lambda: 50, height=lambda: 100), root=object(),
        )
        studio.zoom_preview_background=lambda _view,size: studio.background_cache[1].crop((0,0,*size))

        with patch('app.time.monotonic', side_effect=(1.0, 1.04)), \
             patch('app.ImageTk.PhotoImage', return_value=next_photo) as photo_image:
            result = Studio.update_zoom_preview_photo(studio,(25, 0, 75, 100),(100, 100),'Trasparenza')
            next_result = Studio.update_zoom_preview_photo(studio,(26, 0, 76, 100),(100, 100),'Trasparenza')

        self.assertTrue(result)
        self.assertTrue(next_result)
        shown = photo_image.call_args.args[0]
        self.assertEqual(shown.getpixel((40, 50)), (220, 30, 40, 255))
        self.assertEqual(shown.getpixel((80, 50)), (244, 244, 244, 255))
        self.assertEqual(studio.zoom_preview_source[1][2], (26, 0, 76, 100))

    def test_throttled_preview_does_not_transform_the_cached_image(self):
        doc = SimpleNamespace(composition_revision=7)
        studio = SimpleNamespace(
            doc=doc,
            zoom_preview_source=(Image.new('RGBA', (50, 100)),
                                 (id(doc), 7, (0, 0, 50, 100), 'Trasparenza', True, ())),
            zoom_preview_last_render=0.0,
            zoom_preview_mode_signature=lambda: (),
            preview_ai=SimpleNamespace(get=lambda: False), ai_mask=None, ai_layer=None,
            adjustment_preview=None, free_transform_state=None, puppet=None,
            move_preview_active=False, paint_stroke=None, wand_stroke=None,
            layer_preview_timer=None,
        )

        with patch('app.time.monotonic', return_value=0.01), \
             patch.object(Image.Image, 'transform', side_effect=AssertionError('unexpected transform')):
            result = Studio.update_zoom_preview_photo(studio,(0, 0, 50, 100),(50, 100),'Trasparenza')

        self.assertIsNone(result)

    def test_coalesced_frame_keeps_current_canvas_image_geometry(self):
        doc = SimpleNamespace(size=(100, 100), composition_revision=7)
        canvas = SimpleNamespace(
            winfo_width=lambda: 100, winfo_height=lambda: 100,
            canvasx=lambda _x: 0, canvasy=lambda _y: 0,
        )
        studio = SimpleNamespace(
            doc=doc,
            zoom_preview_source=(Image.new('RGBA', (100, 100)),
                                 (id(doc), 7, (0, 0, 100, 100), 'Trasparenza', True, ())),
            zoom_preview_mode_signature=lambda: (),
            preview_ai=SimpleNamespace(get=lambda: False), ai_mask=None, ai_layer=None,
            adjustment_preview=None, free_transform_state=None, puppet=None,
            move_preview_active=False, paint_stroke=None, wand_stroke=None,
            layer_preview_timer=None, view=SimpleNamespace(get=lambda: 'Trasparenza'),
            canvas=canvas, zoom=1.0, recenter=False,
            cursor_image_origin=(12, 34),
            update_zoom_preview_photo=Mock(return_value=None),
        )

        result = Studio.render_zoom_preview(studio)

        self.assertTrue(result)
        studio.update_zoom_preview_photo.assert_called_once()
        self.assertEqual(studio.cursor_image_origin, (12, 34))


if __name__ == '__main__':
    unittest.main()
