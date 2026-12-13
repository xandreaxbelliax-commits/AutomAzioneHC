import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from brush_presets import BrushPresetStore, BrushPresetUI, brush_defaults, validate_brush, validate_tool_brush_settings


class Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class PreviewCanvas:
    def __init__(self):
        self.images = []

    def winfo_exists(self):
        return True

    def winfo_width(self):
        return 220

    def delete(self, _tag):
        self.images.clear()

    def create_image(self, *_args, **kwargs):
        self.images.append(kwargs['image'])


class BrushPresetTests(unittest.TestCase):
    def test_validates_tip_and_ranges(self):
        self.assertEqual(validate_brush({'tip': 'Quadrata'})['tip'], 'Quadrata')
        self.assertEqual(validate_brush({'tip': 'Diamante'})['tip'], 'Diamante')
        with self.assertRaises(ValueError):
            validate_brush({'size': 0})
        with self.assertRaises(ValueError):
            validate_brush({'tip': 'Pennello non valido'})

    def test_default_is_protected_and_named_presets_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            store = BrushPresetStore(Path(folder) / 'brush_presets.json')
            store.write(store.load())
            self.assertEqual(store.save('Matita', {**brush_defaults(), 'tip': 'Quadrata'}), 'Matita')
            self.assertEqual(store.load()['Matita']['tip'], 'Quadrata')
            with self.assertRaises(ValueError):
                store.delete('Default')
            store.delete('Matita')
            self.assertNotIn('Matita', store.load())

    def test_spacing_and_flow_are_validated_and_tool_settings_stay_distinct(self):
        settings=validate_tool_brush_settings({'Pennello':{'spacing':120,'flow':65,'stabilization':70},'Gomma':{'flow':35}})
        self.assertEqual(settings['Pennello']['spacing'],120)
        self.assertEqual(settings['Pennello']['flow'],65)
        self.assertEqual(settings['Pennello']['stabilization'],70)
        self.assertEqual(settings['Gomma']['flow'],35)
        self.assertEqual(settings['Timbro clone']['flow'],100)
        with self.assertRaises(ValueError):validate_brush({'flow':0})
        with self.assertRaises(ValueError):validate_brush({'stabilization':501})

    def test_existing_brush_presets_get_zero_stabilization(self):
        settings=validate_brush({'size':24,'tip':'Quadrata'})
        self.assertEqual(settings['stabilization'],0)

    def test_localized_brush_type_choice_loads_the_matching_quick_preset(self):
        selected = Mock()
        studio = SimpleNamespace(
            brush_type_choice_var=Value('Pencil'),
            brush_quick_preset_by_label={'Pencil': 'Matita'},
            select_quick_brush_preset=selected,
        )

        BrushPresetUI.choose_brush_type_preset(studio)

        selected.assert_called_once_with('Matita')

    def test_brush_stroke_preview_updates_in_settings_and_gallery_tabs(self):
        settings_canvas = PreviewCanvas()
        gallery_canvas = PreviewCanvas()
        studio = SimpleNamespace(
            brush_preview_after='scheduled',
            brush_preview_canvases=[settings_canvas, gallery_canvas],
            brush_preview_images={},
            current_brush_settings=Mock(return_value={'tip': 'Rotonda'}),
            foreground=Value('#20d7eb'),
            root=object(),
        )

        with patch('brush_presets.render_brush_preview', return_value='sample'), \
             patch('brush_presets.ImageTk.PhotoImage', side_effect=lambda image, master: f'photo:{image}'):
            BrushPresetUI.refresh_brush_preview(studio)

        self.assertEqual(len(settings_canvas.images), 1)
        self.assertEqual(len(gallery_canvas.images), 1)
        self.assertEqual(settings_canvas.images[0], 'photo:sample')
        self.assertEqual(gallery_canvas.images[0], 'photo:sample')

    def test_selected_quick_brush_has_a_clear_visual_highlight(self):
        soft=Mock();hard=Mock()
        studio=SimpleNamespace(brush_quick_preset_var=Value('Pennello morbido'),
            brush_quick_preset_buttons={'Pennello morbido':soft,'Pennello duro':hard})

        BrushPresetUI.refresh_quick_brush_preset_buttons(studio)

        soft.configure.assert_called_once_with(relief='sunken',highlightbackground='#20d9f2',
            highlightcolor='#20d9f2',highlightthickness=3)
        hard.configure.assert_called_once_with(relief='raised',highlightbackground='#52616d',
            highlightcolor='#52616d',highlightthickness=1)

    def test_loading_custom_preset_clears_the_quick_brush_type_label(self):
        studio = SimpleNamespace(
            brush_preset_selected=Value('Mio preset'),
            brush_presets={'Mio preset': brush_defaults()},
            apply_brush_settings=Mock(),
            brush_settings_active_tool='Pennello',
            brush_tool_settings={'Pennello': brush_defaults()},
            current_brush_settings=Mock(return_value=brush_defaults()),
            save_brush_tool_settings=Mock(),
            brush_preset_name=Value(''),
            brush_preset_note=Value(''),
            brush_quick_preset_var=Value('Matita'),
            brush_type_choice_var=Value('Pencil'),
            refresh_quick_brush_preset_buttons=Mock(),
            refresh_brush_preset_delete=Mock(),
            schedule_brush_preview=Mock(),
        )

        BrushPresetUI.load_brush_preset(studio)

        self.assertEqual(studio.brush_quick_preset_var.get(), '')
        self.assertEqual(studio.brush_type_choice_var.get(), '')
        studio.refresh_quick_brush_preset_buttons.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
