import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import Studio


class FakeCanvas:
    def __init__(self):
        self.items = {}
        self.next_id = 1
        self.scroll_x = 0
        self.scroll_y = 0

    def _create(self, kind, coords, options):
        item = self.next_id
        self.next_id += 1
        self.items[item] = {'type': kind, 'coords': tuple(coords), 'options': dict(options)}
        return item

    def create_image(self, *coords, **options):
        return self._create('image', coords, options)

    def create_line(self, *coords, **options):
        return self._create('line', coords, options)

    def create_oval(self, *coords, **options):
        return self._create('oval', coords, options)

    def coords(self, item, *coords):
        self.items[item]['coords'] = tuple(coords)

    def itemconfigure(self, item, **options):
        self.items[item]['options'].update(options)

    def type(self, item):
        return self.items.get(item, {}).get('type', '')

    def delete(self, selector):
        if isinstance(selector, int):
            self.items.pop(selector, None)
            return
        for item, record in list(self.items.items()):
            if selector in record['options'].get('tags', ()):
                del self.items[item]

    def tag_raise(self, tag):
        return None

    def canvasx(self, x):
        return x + self.scroll_x

    def canvasy(self, y):
        return y + self.scroll_y

    def winfo_width(self):
        return 512

    def winfo_height(self):
        return 512


class FakePhoto:
    def __init__(self, image, master=None):
        self.image = image.copy()
        self.paste_count = 0

    def paste(self, image):
        self.image = image.copy()
        self.paste_count += 1


class LassoMarkerTileTests(unittest.TestCase):
    def make_studio(self, points):
        studio = Studio.__new__(Studio)
        studio.doc = SimpleNamespace(size=(1200, 1200))
        studio.canvas = FakeCanvas()
        studio.root = object()
        studio.scale = 1.0
        studio.ox = studio.oy = 0
        studio.lasso_mode = 'replace'
        studio.lasso_points = points
        studio.cursor_position = None
        studio.lasso_marker_cache = None
        studio.lasso_trace_cache = None
        studio.draw_lasso_preview = lambda: None
        studio.draw_brush_cursor = lambda: None
        return studio

    def test_dense_trace_uses_reusable_image_tiles_and_incremental_updates(self):
        studio = self.make_studio([(20, 20)] * 300)
        with patch('app.ImageTk.PhotoImage', FakePhoto):
            studio.draw_lasso_trace()
            marker_items = [item for item in studio.canvas.items.values()
                            if 'lasso_marker' in item['options'].get('tags', ())]
            self.assertEqual(len(marker_items), 1)
            self.assertFalse(any(item['type'] == 'oval' for item in studio.canvas.items.values()))

            tile = next(iter(studio.lasso_marker_cache['tiles'].values()))
            first_photo = tile['photo']
            studio.lasso_points.append((60, 20))
            studio.draw_lasso_trace()

        self.assertEqual(first_photo.paste_count, 1)
        self.assertEqual(studio.lasso_marker_cache['length'], 301)
        self.assertEqual(len(studio.lasso_marker_cache['tiles']), 1)

    def test_new_tile_and_geometry_change_rebuild_visible_marker_surface(self):
        studio = self.make_studio([(20, 20)] * 300)
        with patch('app.ImageTk.PhotoImage', FakePhoto):
            studio.draw_lasso_trace()
            studio.lasso_points.append((130, 20))
            studio.draw_lasso_trace()
            self.assertEqual(len(studio.lasso_marker_cache['tiles']), 2)

            studio.scale = 2.0
            studio.draw_lasso_trace()

        marker_items = [item for item in studio.canvas.items.values()
                        if 'lasso_marker' in item['options'].get('tags', ())]
        self.assertEqual(len(marker_items), 2)
        self.assertEqual(studio.lasso_marker_cache['length'], 301)

    def test_dense_markers_rebuild_only_for_the_current_viewport_after_pan(self):
        studio = self.make_studio([(20, 20)] * 300 + [(800, 800)])
        with patch('app.ImageTk.PhotoImage', FakePhoto):
            studio.draw_lasso_trace()
            self.assertEqual(set(studio.lasso_marker_cache['tiles']), {(0, 0)})

            studio.canvas.scroll_x = 700
            studio.canvas.scroll_y = 700
            studio.draw_lasso_trace()

        self.assertEqual(set(studio.lasso_marker_cache['tiles']), {(6, 6)})
        marker_items = [item for item in studio.canvas.items.values()
                        if 'lasso_marker' in item['options'].get('tags', ())]
        self.assertEqual(len(marker_items), 1)

if __name__ == '__main__':
    unittest.main()
