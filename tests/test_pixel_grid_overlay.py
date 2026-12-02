import unittest

from app import Studio


class FakeCanvas:
    def __init__(self):
        self.items = {}
        self.next_id = 1
        self.coordinate_updates = 0

    def create_line(self, *coords, **options):
        item = self.next_id
        self.next_id += 1
        self.items[item] = {'coords': tuple(coords), 'options': dict(options)}
        return item

    def coords(self, item, *coords):
        self.items[item]['coords'] = tuple(coords)
        self.coordinate_updates += 1

    def itemconfigure(self, selector, **options):
        if isinstance(selector, int):
            self.items[selector]['options'].update(options)
            return
        for record in self.items.values():
            if selector in record['options'].get('tags', ()):
                record['options'].update(options)

    def delete(self, selector):
        for item, record in list(self.items.items()):
            if selector in record['options'].get('tags', ()):
                del self.items[item]

    def type(self, item):
        return 'line' if item in self.items else ''

    def tag_raise(self, tag):
        return None


class PixelGridOverlayTests(unittest.TestCase):
    def make_studio(self):
        studio = Studio.__new__(Studio)
        studio.canvas = FakeCanvas()
        studio.pixel_grid_items = []
        studio.pixel_grid_cache_key = None
        return studio

    def test_grid_lines_are_native_canvas_items_and_reused_for_new_view(self):
        studio = self.make_studio()
        viewport = (0, 0, 200, 160, 0, 0, 200, 160)

        studio.update_pixel_grid((0, 0, 100, 80), (200, 160), 2,
                                 (1, 3), (2, 4), viewport, 0, 0)

        self.assertEqual(len(studio.pixel_grid_items), 4)
        first_ids = tuple(studio.pixel_grid_items)
        first_coords = tuple(studio.canvas.items[item]['coords'] for item in first_ids)
        self.assertEqual(first_coords, ((2, 0, 2, 160), (4, 0, 4, 160),
                                        (0, 4, 200, 4), (0, 6, 200, 6)))

        calls = studio.canvas.coordinate_updates
        studio.update_pixel_grid((0, 0, 100, 80), (200, 160), 2,
                                 (1, 3), (2, 4), viewport, 0, 0)
        self.assertEqual(studio.canvas.coordinate_updates, calls)

        studio.clear_canvas_render_items(include_pixel_grid=True)
        self.assertEqual(studio.canvas.items[first_ids[0]]['options']['state'], 'hidden')
        studio.update_pixel_grid((0, 0, 100, 80), (200, 160), 2,
                                 (1, 3), (2, 4), viewport, 0, 0)
        self.assertEqual(studio.canvas.items[first_ids[0]]['options']['state'], 'normal')

        studio.update_pixel_grid((0, 0, 100, 80), (400, 320), 4,
                                 (1, 3), (2, 4), viewport, 0, 0)
        self.assertEqual(tuple(studio.pixel_grid_items), first_ids)
        self.assertEqual(studio.canvas.items[first_ids[0]]['coords'], (4, 0, 4, 160))


if __name__ == '__main__':
    unittest.main()
