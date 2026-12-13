import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

import layer_documents
from editor import Document
from layer_documents import LayerDocumentsUI
from layer_styles_ui import LayerStylesUI


class _LayerList:
    def nearest(self, _y):
        return 0

    def bbox(self, _row):
        return (0, 0, 120, 24)


class _Menu:
    def __init__(self, *_args, **_kwargs):
        self.commands = []

    def add_command(self, **kwargs):
        self.commands.append(kwargs)

    def add_separator(self):
        self.commands.append(None)

    def add_cascade(self, **kwargs):
        self.commands.append(kwargs)

    def tk_popup(self, *_args):
        pass

    def grab_release(self):
        pass

    def destroy(self):
        pass


class _Host(LayerDocumentsUI, LayerStylesUI):
    def __init__(self, root):
        self.root = root
        self.doc = Document(Image.new('RGBA', (8, 8), (180, 120, 60, 255)))
        self.busy = False
        self.selected_panel = None
        self.layer_rows = [0]
        self.selected_layer_ids = {self.doc.layer.identity}
        self.layer_list = _LayerList()
        self.status = SimpleNamespace(set=lambda _message: None)
        self.render_calls = 0
        self.view = SimpleNamespace(get=lambda: 'Trasparenza')

    def button(self, parent, text, command):
        from tkinter import ttk
        return ttk.Button(parent, text=text, command=command)

    def action(self, fn, _message=''):
        return fn()

    def select_panel(self, name):
        self.selected_panel = name

    def sync_independent_selection(self):
        pass

    def refresh_layer_selection(self):
        pass

    def render(self):
        self.render_calls += 1

    def selected_layer_indices(self):
        return [0]

    def open_layers_in_tab(self):
        pass

    def rename_layer(self):
        pass

    def transform_layers(self, _operation):
        pass

    def merge_selected(self):
        pass

    def merge_up(self):
        pass

    def merge_down(self):
        pass

    def duplicate_layer(self):
        pass


class LayerStylesUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
            cls.root.withdraw()
        except tk.TclError as error:
            raise unittest.SkipTest(f'Tk non disponibile: {error}')

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        self.host = _Host(self.root)
        self.panel = tk.Frame(self.root)
        self.host.build_layer_styles_panel(self.panel)
        self.root.update_idletasks()

    def tearDown(self):
        if self.host.layer_style_dialog is not None:
            self.host.cancel_layer_styles_dialog()
        self.panel.destroy()

    def test_context_menu_opens_the_styles_tab_for_the_clicked_layer(self):
        event = SimpleNamespace(y=8, x_root=10, y_root=10)
        with patch.object(layer_documents.tk, 'Menu', _Menu):
            result = self.host.layer_context_menu(event)

        self.assertEqual(result, 'break')
        next(item for item in self.host.layer_popup.commands
             if item and item.get('label') == 'Opzioni livello…')['command']()
        self.assertEqual(self.host.selected_panel, 'Stili')
        self.assertIsNotNone(self.host.layer_style_dialog)
        self.assertEqual(len(self.host.layer_style_pages), 10)

    def test_apply_and_remove_buttons_update_the_active_layer(self):
        self.host.open_layer_styles_dialog()
        self.root.update_idletasks()
        color = self.host.layer_style_values['color_overlay']['color']
        color.set('#12AB34')
        self.host.layer_style_enabled['color_overlay'].set(True)
        self.host.apply_layer_styles_from_panel()

        self.assertEqual(self.host.doc.layer.effects['color_overlay']['color'], '#12AB34')
        self.assertEqual(self.host.doc.composite().getpixel((4, 4)), (18, 171, 52, 255))

        self.host.remove_layer_styles_from_panel()
        self.assertEqual(self.host.doc.layer.effects, {})

    def test_preview_renders_the_layer_style_on_the_document_canvas(self):
        self.host.open_layer_styles_dialog()
        self.root.update_idletasks()
        self.host.layer_style_enabled['stroke'].set(True)
        self.host.layer_style_values['stroke']['color'].set('#00FFFF')
        self.host.update_layer_style_preview()
        self.assertEqual(self.host.layer_style_document_preview[1].size, self.host.doc.size)
        self.assertEqual(self.host.doc.layer.effects, {})
        self.assertFalse(hasattr(self.host, 'layer_style_preview_canvas'))

    def test_live_preview_is_composited_for_the_document_canvas_without_committing(self):
        self.host.open_layer_styles_dialog()
        self.host.layer_style_enabled['color_overlay'].set(True)
        self.host.layer_style_values['color_overlay']['color'].set('#AA2200')
        self.host.layer_style_values['color_overlay']['opacity'].set('100')
        self.host.update_layer_style_preview()

        self.assertIsInstance(self.host.layer_style_document_preview[1], Image.Image)
        self.assertEqual(self.host.layer_style_document_preview[1].getpixel((4, 4)), (170, 34, 0, 255))
        self.assertIs(self.host.layer_style_canvas_preview(), self.host.layer_style_document_preview[1])
        self.assertEqual(self.host.doc.layer.effects, {})
        self.assertGreater(self.host.render_calls, 0)
        self.assertFalse(hasattr(self.host, 'layer_style_preview_canvas'))

    def test_live_preview_does_not_replace_mask_views(self):
        self.host.open_layer_styles_dialog()
        self.host.update_layer_style_preview()
        self.host.view = SimpleNamespace(get=lambda: 'Maschera')
        self.assertIsNone(self.host.layer_style_canvas_preview())

    def test_angle_uses_a_circular_dial_linked_to_its_numeric_field(self):
        self.host.open_layer_styles_dialog()
        self.root.update_idletasks()
        dial = self.host.layer_style_angle_dials['drop_shadow']
        dial.set_angle_from_point(59, 32, 64, 64)
        self.root.update_idletasks()

        self.assertEqual(self.host.layer_style_values['drop_shadow']['angle'].get(), '0')

    def test_cancel_removes_live_preview_and_restores_document_view(self):
        self.host.open_layer_styles_dialog()
        self.host.layer_style_enabled['color_overlay'].set(True)
        self.host.layer_style_values['color_overlay']['color'].set('#AA2200')
        self.host.update_layer_style_preview()
        self.host.cancel_layer_styles_dialog()

        self.assertIsNone(self.host.layer_style_document_preview)
        self.assertGreater(self.host.render_calls, 1)

    def test_copy_and_paste_controls_are_visible_in_styles_panel(self):
        texts = []

        def visit(widget):
            try:
                text = widget.cget('text')
                if text:
                    texts.append(text)
            except tk.TclError:
                pass
            for child in widget.winfo_children():
                visit(child)

        visit(self.panel)
        self.assertIn('Copia stili livello', texts)
        self.assertIn('Incolla stili livello', texts)

    def test_copy_paste_and_clear_style_commands_work_on_selected_layer(self):
        self.host.open_layer_styles_dialog()
        self.host.layer_style_enabled['color_overlay'].set(True)
        self.host.layer_style_values['color_overlay']['color'].set('#AA2200')
        self.host.apply_layer_styles_dialog()
        expected = dict(self.host.doc.layer.effects)

        self.host.copy_layer_styles()
        self.host.clear_selected_layer_styles()
        self.assertEqual(self.host.doc.layer.effects, {})
        self.host.paste_layer_styles()
        self.assertEqual(self.host.doc.layer.effects, expected)

    def test_context_menu_exposes_the_style_transfer_commands(self):
        self.host.doc.layer.effects = {
            'color_overlay': {'enabled': True, 'color': '#AA2200', 'opacity': 100},
        }
        event = SimpleNamespace(y=8, x_root=10, y_root=10)
        with patch.object(layer_documents.tk, 'Menu', _Menu):
            self.host.layer_context_menu(event)

        commands = {item['label']: item for item in self.host.layer_popup.commands if item}
        self.assertEqual(commands['Incolla stili livello']['state'], 'disabled')
        self.assertEqual(commands['Rimuovi stili livello']['state'], 'normal')
        commands['Copia stili livello']['command']()
        self.assertEqual(self.host.layer_style_clipboard['color_overlay']['color'], '#AA2200')

    def test_incomplete_numeric_input_does_not_break_preview_collection(self):
        self.host.open_layer_styles_dialog()
        self.host.layer_style_enabled['stroke'].set(True)
        self.host.layer_style_values['stroke']['size'].set('')
        self.assertEqual(self.host._collect_layer_style_effects()['stroke']['size'], 3)


if __name__ == '__main__':
    unittest.main()
