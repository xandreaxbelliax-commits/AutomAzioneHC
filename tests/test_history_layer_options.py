import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from editor import Document
from edit_history import EditHistory
from history_archive import read_edit_history, write_edit_history


class LayerOptionHistoryTests(unittest.TestCase):
    def make_app(self, document):
        return SimpleNamespace(
            doc=document,
            lasso_points=[],
            lasso_mode='replace',
            lasso_history=[],
            video_enabled=set(),
            video_deleted=set(),
            video_results={},
            busy=False,
            wand_stroke=None,
            closed_lasso=None,
            status=SimpleNamespace(set=lambda _message: None),
            refresh_layers=lambda: None,
            render=lambda: None,
        )

    def test_layer_option_changes_are_separate_history_states(self):
        document = Document(Image.new('RGBA', (2, 2), (25, 30, 40, 255)))
        history = EditHistory(self.make_app(document))
        history.record()

        document.layer.blend_mode = 'multiply'
        document.layer.lock_pixels = True
        document.layer.lock_alpha = True
        document.layer.lock_position = True
        document.layer.clipped_to_below = True
        document.layer.group_id = 'g1'
        document.layer.group_name = 'Personaggio'
        document.layer.group_visible = False
        document.changed()
        history.record()

        self.assertEqual(len(history.states), 2)
        before = history.states[0][2][2][0][0]
        after = history.states[1][2][2][0][0]
        self.assertEqual(before.blend_mode, 'normal')
        self.assertEqual(after.blend_mode, 'multiply')
        self.assertFalse(before.lock_pixels)
        self.assertTrue(after.lock_pixels)
        self.assertEqual(after.group_name, 'Personaggio')

        history.go(0)
        self.assertEqual(document.layer.blend_mode, 'normal')
        self.assertFalse(document.layer.lock_pixels)
        self.assertFalse(document.layer.group_id)
        history.go(1)
        self.assertEqual(document.layer.blend_mode, 'multiply')
        self.assertTrue(document.layer.lock_pixels)
        self.assertEqual(document.layer.group_name, 'Personaggio')

    def test_saved_history_keeps_layer_options_in_each_state(self):
        document = Document(Image.new('RGBA', (2, 2), (25, 30, 40, 255)))
        history = EditHistory(self.make_app(document))
        history.record()

        document.layer.blend_mode = 'multiply'
        document.layer.lock_pixels = True
        document.layer.lock_alpha = True
        document.layer.lock_position = True
        document.layer.clipped_to_below = True
        document.layer.group_id = 'g1'
        document.layer.group_name = 'Personaggio'
        document.layer.group_visible = False
        document.changed()
        history.record()

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'history.aahc'
            document.save(path)
            with zipfile.ZipFile(path, 'a', zipfile.ZIP_DEFLATED) as archive:
                write_edit_history(archive, document, history.export_data())

            loaded, _ = Document.load(path)
            payload = read_edit_history(path, loaded)

        before = payload['states'][0]['saved']['state'][0][0]
        after = payload['states'][1]['saved']['state'][0][0]
        self.assertEqual(before.blend_mode, 'normal')
        self.assertEqual(after.blend_mode, 'multiply')
        self.assertTrue(after.lock_pixels)
        self.assertTrue(after.lock_alpha)
        self.assertTrue(after.lock_position)
        self.assertTrue(after.clipped_to_below)
        self.assertEqual(after.group_id, 'g1')
        self.assertEqual(after.group_name, 'Personaggio')
        self.assertFalse(after.group_visible)

        restored_history = EditHistory(self.make_app(loaded))
        restored_history.load_data(payload, loaded)
        restored_history.go(0)
        self.assertEqual(loaded.layer.blend_mode, 'normal')
        self.assertFalse(loaded.layer.lock_pixels)
        self.assertFalse(loaded.layer.group_id)
        restored_history.go(1)
        self.assertEqual(loaded.layer.blend_mode, 'multiply')
        self.assertTrue(loaded.layer.lock_pixels)
        self.assertEqual(loaded.layer.group_name, 'Personaggio')


if __name__ == '__main__':
    unittest.main()
