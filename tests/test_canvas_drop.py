import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from app import Studio


class CanvasDropTests(unittest.TestCase):
    def test_project_drop_on_canvas_opens_the_project_document(self):
        studio = Studio.__new__(Studio)
        studio.busy = False
        studio.puppet_apply_guard = Mock(return_value=False)
        studio.open = Mock(return_value=True)
        paths = [r'C:\progetti\illustrazione.aahc']

        accepted = Studio.handle_canvas_drop(studio, paths)

        self.assertTrue(accepted)
        studio.open.assert_called_once_with(paths)

    def test_legacy_project_drop_on_canvas_also_opens_as_document(self):
        studio = Studio.__new__(Studio)
        studio.busy = False
        studio.puppet_apply_guard = Mock(return_value=False)
        studio.open = Mock(return_value=True)
        paths = [r'C:\progetti\vecchio.scontorno']

        accepted = Studio.handle_canvas_drop(studio, paths)

        self.assertTrue(accepted)
        studio.open.assert_called_once_with(paths)

    def test_image_drop_still_imports_images_as_layers(self):
        studio = Studio.__new__(Studio)
        studio.busy = False
        studio.puppet_apply_guard = Mock(return_value=False)
        studio.open = Mock(return_value=True)
        studio.doc = SimpleNamespace(size=(80, 60), composition_revision=0,
                                     active=0, snapshot_for_composition=Mock())
        studio.cached_revision = None
        studio.cached_document = None
        studio.composition_damage = None
        studio.paint_dirty = None
        studio.move_preview_active = False
        studio.paint_stroke = None
        studio.wand_stroke = None
        studio.adjustment_preview = None
        studio.free_transform_state = None
        studio.run_job = Mock(return_value=True)

        accepted = Studio.handle_canvas_drop(studio, [r'C:\immagini\sfondo.png'])

        self.assertTrue(accepted)
        studio.run_job.assert_called_once()
        studio.open.assert_not_called()


if __name__ == '__main__':
    unittest.main()
