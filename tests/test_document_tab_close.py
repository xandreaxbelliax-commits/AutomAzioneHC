import unittest

from document_tabs import document_tab_label, document_window_title, tab_bounds_at, tab_close_hit


class DocumentTabCloseTests(unittest.TestCase):
    def test_window_title_keeps_variant_identity_with_and_without_document(self):
        self.assertEqual(document_window_title(), 'AutomAzioneHC')
        self.assertEqual(document_window_title('scena.scontorno', True),
                         'scena.scontorno * — AutomAzioneHC')

    def test_close_mark_is_inside_each_tab_label(self):
        self.assertEqual(document_tab_label("immagine.png"), "immagine.png  ×")
        self.assertEqual(document_tab_label("immagine.png", True), "immagine.png *  ×")

    def test_click_on_tab_close_area_matches(self):
        bbox = (20, 0, 120, 24)
        self.assertTrue(tab_close_hit(130, bbox))
        self.assertTrue(tab_close_hit(120, bbox))
        self.assertFalse(tab_close_hit(110, bbox))

    def test_missing_tab_bounds_do_not_close(self):
        self.assertFalse(tab_close_hit(10, None))
        self.assertFalse(tab_close_hit(10, (0, 0, 0, 0)))

    def test_close_hit_uses_tab_extent_when_ttk_bbox_is_unavailable(self):
        class NotebookWithoutBbox:
            def winfo_width(self):
                return 300

            def winfo_height(self):
                return 28

            def index(self, location):
                x, y = map(int, location[1:].split(','))
                if 0 <= y < 28 and 20 <= x < 170:
                    return 0
                if 0 <= y < 28 and 170 <= x < 280:
                    return 1
                raise ValueError('outside tabs')

        bounds = tab_bounds_at(NotebookWithoutBbox(), tab_index=0,
                               event_x=165, event_y=12)
        self.assertEqual(bounds, (20, 0, 150, 28))
        self.assertTrue(tab_close_hit(165, bounds))
        self.assertFalse(tab_close_hit(145, bounds))


if __name__ == "__main__":
    unittest.main()
