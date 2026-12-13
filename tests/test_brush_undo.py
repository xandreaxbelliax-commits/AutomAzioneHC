import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from PIL import Image

from app import Studio
from editor import Document, Layer
from edit_history import EditHistory


class Flag:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class BrushUndoTests(unittest.TestCase):
    def test_brush_size_control_is_diameter_when_painting(self):
        studio = Studio.__new__(Studio)
        studio.doc = SimpleNamespace(composition_revision=0, revision=1,
                                     last_dirty_box=None, layer=SimpleNamespace(identity='layer'))
        studio.doc.paint = Mock()
        studio.paint_dirty = None
        studio.brush = Flag(16)
        studio.brush_edge = Flag('Netto')
        studio.brush_hardness = Flag(100)
        studio.brush_opacity = Flag(100)
        studio.brush_spacing = Flag(0)
        studio.brush_flow = Flag(100)
        studio.brush_tip = Flag('Rotonda')
        studio.foreground = Flag('#000000')
        studio.tool = Flag('Pennello')
        studio.paint_stroke = None
        studio.paint_stroke_state = None

        studio.paint_at((8, 8))

        self.assertEqual(studio.doc.paint.call_args.args[1], 8)

    def test_ctrl_z_and_ctrl_y_restore_brush_pixels_without_changing_other_layers_or_selection(self):
        document = Document(Image.new('RGBA', (16, 16), (0, 0, 0, 0)))
        document.layers.append(Layer('Other', Image.new('RGBA', (16, 16), (20, 40, 60, 255))))
        selection = Image.new('L', (16, 16), 0)
        selection.putpixel((2, 3), 127)
        selection.putpixel((8, 8), 255)
        document.selection = selection
        original = document.layer.pixels.copy()
        other_layer = document.layers[1].pixels.copy()
        original_selection = document.selection.copy()
        studio = Studio.__new__(Studio)
        studio.doc = document
        studio.busy = False
        studio.lasso_points = []
        studio.lasso_mode = 'replace'
        studio.video_enabled = set()
        studio.video_deleted = set()
        studio.video_results = {}
        studio.lasso_edit_drag = None
        studio.lasso_angle_drag = None
        studio.layer_transform_undo_stack = []
        studio.canvas_resize_undo_stack = []
        studio.upscale_undo_stack = []
        studio.crop_rect = None
        studio.crop_drag = None
        studio.video_paste_undo = []
        studio.root = SimpleNamespace(focus_get=lambda: None)
        studio.video_list = object()
        studio.video_is_overlay = False
        studio.video_history = []
        studio.opacity_stroke = None
        studio.paint_stroke = None
        studio.paint_stroke_state = None
        studio.paint_dirty = None
        studio.lasso_history = []
        studio.closed_lasso_stack = []
        studio.action = lambda operation, *_args, **_kwargs: operation()
        studio.independent_selection = Flag(False)
        studio.refresh_layers = Mock()
        studio.render = Mock()
        studio.status = SimpleNamespace(set=Mock())
        studio.wand_stroke = None
        studio.edit_history = EditHistory(studio)
        studio.edit_history.record()

        document.checkpoint()
        base_pixels = document.layer.pixels
        document.layer.pixels = base_pixels.copy()
        document.paint((8, 8), 4, erase=False, opacity=100, hardness=100,
                       color='#e84a9b', inplace=True)
        self.assertNotEqual(document.layer.pixels.tobytes(), original.tobytes())

        Studio.undo(studio)

        self.assertEqual(document.layer.pixels.tobytes(), original.tobytes())
        self.assertEqual(document.layers[1].pixels.tobytes(), other_layer.tobytes())
        self.assertEqual(document.selection.tobytes(), original_selection.tobytes())
        self.assertEqual(studio.edit_history.index, 0)

        Studio.redo(studio)

        self.assertNotEqual(document.layer.pixels.tobytes(), original.tobytes())
        self.assertEqual(document.layers[1].pixels.tobytes(), other_layer.tobytes())
        self.assertEqual(document.selection.tobytes(), original_selection.tobytes())
        self.assertEqual(studio.edit_history.index, 1)


if __name__ == '__main__':
    unittest.main()
