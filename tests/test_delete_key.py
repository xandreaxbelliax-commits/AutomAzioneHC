import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from app import Studio


class Flag:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class DeleteKeyTests(unittest.TestCase):
    def make_studio(self, tool='Sposta livello', selection=None, auto_select=True,
                    selected_layers=(0,), focus=None):
        layer_list = object()
        video_list = object()
        canvas = object()
        studio = Studio.__new__(Studio)
        studio.puppet = None
        studio.doc = SimpleNamespace(selection=selection)
        studio.busy = False
        studio.root = SimpleNamespace(focus_get=lambda: focus if focus is not None else canvas)
        studio.layer_list = layer_list
        studio.video_list = video_list
        studio.lasso_points = []
        studio.tool = Flag(tool)
        studio.canvas_auto_select = Flag(auto_select)
        studio.selected_layer_indices = Mock(return_value=list(selected_layers))
        studio.remove_layer = Mock()
        studio.delete_selected = Mock()
        studio.ai_preview_is_active = Mock(return_value=False)
        studio.layer_move_start = None
        studio.last_point = None
        studio.move_preview_active = False
        studio.moving_layer_cache = None
        studio.moving_screen_cache = None
        studio.moving_viewport_group_cache = None
        studio.moving_selected_source = None
        studio.moving_preview_approximate = False
        studio.draw_ruler_snap_feedback = Mock()
        studio._test_widgets = (layer_list, video_list)
        return studio

    def test_delete_on_canvas_in_move_tool_removes_selected_layer(self):
        studio = self.make_studio()

        result = Studio.delete_key(studio)

        self.assertEqual(result, 'break')
        studio.remove_layer.assert_called_once_with()
        studio.delete_selected.assert_not_called()

    def test_delete_with_pixel_selection_keeps_erasing_pixels(self):
        studio = self.make_studio(selection=object())

        result = Studio.delete_key(studio)

        self.assertEqual(result, 'break')
        studio.delete_selected.assert_called_once_with()
        studio.remove_layer.assert_not_called()

    def test_navigate_without_canvas_auto_select_does_not_remove_layer(self):
        studio = self.make_studio(tool='Naviga', auto_select=False)

        result = Studio.delete_key(studio)

        self.assertEqual(result, 'break')
        studio.delete_selected.assert_called_once_with()
        studio.remove_layer.assert_not_called()

    def test_delete_during_layer_drag_clears_transient_move_preview(self):
        studio = self.make_studio()
        studio.layer_move_start = (1, (('layer', 10, 20),))
        studio.last_point = (10, 20)
        studio.move_preview_active = True
        studio.moving_layer_cache = object()
        studio.moving_screen_cache = object()
        studio.moving_viewport_group_cache = object()
        studio.moving_selected_source = object()
        studio.moving_preview_approximate = True
        captured = {}

        def remove_layer():
            captured.update(
                move_start=studio.layer_move_start,
                last_point=studio.last_point,
                preview=studio.move_preview_active,
                moving_layer=studio.moving_layer_cache,
                screen=studio.moving_screen_cache,
                viewport=studio.moving_viewport_group_cache,
                source=studio.moving_selected_source,
                approximate=studio.moving_preview_approximate,
            )

        studio.remove_layer.side_effect = remove_layer

        Studio.delete_key(studio)

        self.assertEqual(captured['move_start'], None)
        self.assertEqual(captured['last_point'], None)
        self.assertFalse(captured['preview'])
        self.assertIsNone(captured['moving_layer'])
        self.assertIsNone(captured['screen'])
        self.assertIsNone(captured['viewport'])
        self.assertIsNone(captured['source'])
        self.assertFalse(captured['approximate'])
        studio.draw_ruler_snap_feedback.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
