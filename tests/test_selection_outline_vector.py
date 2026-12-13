import tkinter as tk
import unittest

from PIL import Image, ImageDraw

import numpy as np

from app import (Studio, selection_outline_contour_path,
                 selection_vector_contours_usable)
from editor import Document


class DenseSelectionOutlineVectorTests(unittest.TestCase):
    def test_high_zoom_outline_keeps_contrasting_phases_without_changing_mask(self):
        root = tk.Tk()
        root.geometry('1200x800')
        root.attributes('-alpha', 0.0)
        studio = Studio(root)
        try:
            size = (96, 80)
            document = Document(Image.new('RGBA', size, 'white'))
            selection = Image.new('L', size, 0)
            ImageDraw.Draw(selection).ellipse((12, 10, 78, 70), fill=255)
            original_mask = selection.tobytes()
            document.selection = selection
            document.selection_revision = 1

            studio.doc = document
            studio.preview_selection.set(False)
            studio.show_delete_area.set(False)
            studio.scale = 16.0
            studio.ox = studio.oy = 0
            studio.selection_outline_cache = []
            studio.selection_vector_cache = None
            studio.canvas.delete('selection_outline')

            studio.draw_selection_outline((0, 0, *size), (size[0] * 16, size[1] * 16), place=True)
            root.update_idletasks()

            self.assertTrue(studio.ants_vector_mode)
            self.assertEqual(document.selection.tobytes(), original_mask)
            white, black = studio.ants_vector_items[0]
            self.assertEqual(studio.canvas.itemcget(white, 'fill'), 'white')
            self.assertEqual(studio.canvas.itemcget(black, 'fill'), 'black')
            self.assertTrue(studio.canvas.itemcget(white, 'dash'))
            self.assertTrue(studio.canvas.itemcget(black, 'dash'))
        finally:
            root.destroy()

    def test_two_by_two_island_does_not_force_raster_fallback(self):
        import cv2

        mask = np.zeros((399, 600), dtype=np.uint8)
        cv2.ellipse(mask, (210, 195), (170, 165), 0, 0, 360, 255, -1)
        mask[100:102, 500:502] = 255
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

        self.assertTrue(selection_vector_contours_usable(contours))

    def test_single_pixel_island_keeps_main_outline_on_vector_path(self):
        root = tk.Tk()
        root.geometry('1200x800')
        root.attributes('-alpha', 0.0)
        studio = Studio(root)
        try:
            size = (600, 399)
            document = Document(Image.new('RGBA', size, (40, 40, 40, 255)))
            selection = Image.new('L', size, 0)
            ImageDraw.Draw(selection).ellipse((40, 30, 380, 360), fill=255)
            selection.putpixel((500, 100), 255)
            document.selection = selection
            document.selection_revision = 1

            studio.doc = document
            studio.preview_selection.set(False)
            studio.show_delete_area.set(False)
            studio.scale = 1.0
            studio.ox = studio.oy = 0
            studio.selection_outline_cache = []
            studio.selection_vector_cache = None
            studio.canvas.delete('selection_outline')

            studio.draw_selection_outline((0, 0, *size), size, place=True)
            root.update_idletasks()

            self.assertTrue(studio.ants_vector_mode)
            self.assertFalse(studio.ants_bitmap_mode)
            self.assertEqual(len(studio.ants_vector_contours), 2)
            self.assertEqual(len(studio.ants_vector_items), 2)
            small_index = min(range(len(studio.ants_vector_contours)),
                              key=lambda index: len(studio.ants_vector_contours[index]))
            small_contour = studio.ants_vector_contours[small_index]
            self.assertEqual(len(small_contour), 1)
            path = selection_outline_contour_path(small_contour)
            self.assertEqual(path.shape, (4, 2))
            self.assertEqual(path.tolist(), [[500.0, 100.0], [501.0, 100.0],
                                             [501.0, 101.0], [500.0, 101.0]])
            white, black = studio.ants_vector_items[small_index]
            self.assertTrue(studio.canvas.type(white))
            self.assertTrue(studio.canvas.type(black))
        finally:
            root.destroy()

    def test_only_tiny_outlines_stay_on_bitmap_path(self):
        contour = np.asarray([[[12, 34]]], dtype=np.int32)
        self.assertFalse(selection_vector_contours_usable((contour,)))

    def test_vector_path_keeps_a_short_contour_closed(self):
        contour = np.asarray([[[12, 34]], [[12, 35]]], dtype=np.int32)
        path = selection_outline_contour_path(contour)
        self.assertEqual(path.tolist(), [[12.0, 34.0], [13.0, 34.0],
                                         [13.0, 35.0], [12.0, 35.0]])


if __name__ == '__main__':
    unittest.main()
