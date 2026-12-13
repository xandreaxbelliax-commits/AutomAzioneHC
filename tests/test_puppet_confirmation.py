import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app import Studio
import shortcuts


class PuppetConfirmationTests(unittest.TestCase):
    def test_enter_is_routed_before_widget_class_bindings(self):
        class FakeRoot:
            def __init__(self):
                self._tags=('canvas','Canvas','root','all')
                self.class_bindings={}
                self.focus=object()
            def bind_class(self,tag,sequence,callback):
                self.class_bindings[(tag,sequence)]=callback
            def bind_all(self,*args,**kwargs):pass
            def bindtags(self,*args):
                if args:self._tags=args[0]
                return self._tags
            def winfo_children(self):return ()
            def focus_get(self):return self.focus
            def grab_current(self):return None

        root=FakeRoot()
        studio=SimpleNamespace(root=root,doc=object(),puppet={'closed':False})
        studio.shortcut_bindings=dict(shortcuts.DEFAULT_BINDINGS)
        studio.route_puppet_hotkey=Mock(return_value='break')
        for name in ('open','close_document','undo','redo','copy','cut','paste_new','paste_here',
                     'duplicate_layer','begin_free_transform','merge_down','merge_visible',
                     'rename_layer','invert_selection','deselect','lasso_magnet_toggle_shortcut',
                     'delete_key','open_command_palette','swap_color_shortcut'):
            setattr(studio,name,Mock())
        studio.document_tabs=None
        studio.tool=SimpleNamespace(get=lambda:'Marionetta')

        shortcuts.install(studio)
        tag=next(iter(root.bindtags()))
        dispatch=root.class_bindings[(tag,'<KeyPress>')]
        for keysym in ('Return','KP_Enter'):
            with self.subTest(keysym=keysym):
                event=SimpleNamespace(keysym=keysym,state=0)
                self.assertEqual(dispatch(event),'break')
                studio.route_puppet_hotkey.assert_called_with(event)

    def test_enter_confirms_even_when_focus_is_on_a_numeric_control(self):
        class TextControl:
            pass

        state={'closed':False,'applying':False}
        studio=Studio.__new__(Studio)
        studio.puppet=state
        studio.root=SimpleNamespace(focus_get=lambda:TextControl())
        studio.apply_puppet=Mock()
        studio.confirm=Mock()
        event=SimpleNamespace(keysym='Return')

        with patch('app.tk.Entry',TextControl), patch('app.ttk.Entry',TextControl), \
             patch('app.ttk.Spinbox',TextControl), patch('app.ttk.Combobox',TextControl), \
             patch('app.tk.Text',TextControl):
            result=Studio.route_puppet_hotkey(studio,event,studio.confirm)

        self.assertEqual(result,'break')
        studio.apply_puppet.assert_called_once_with(state)
        studio.confirm.assert_not_called()

    def test_other_global_shortcuts_remain_suppressed_in_text_controls(self):
        class TextControl:
            pass

        studio=Studio.__new__(Studio)
        studio.puppet={'closed':False,'applying':False}
        studio.root=SimpleNamespace(focus_get=lambda:TextControl())
        studio.apply_puppet=Mock()
        studio.puppet_key_action=Mock()

        with patch('app.tk.Entry',TextControl), patch('app.ttk.Entry',TextControl), \
             patch('app.ttk.Spinbox',TextControl), patch('app.ttk.Combobox',TextControl), \
             patch('app.tk.Text',TextControl):
            result=Studio.route_puppet_hotkey(studio,SimpleNamespace(keysym='z'))

        self.assertIsNone(result)
        studio.puppet_key_action.assert_not_called()
        studio.apply_puppet.assert_not_called()


if __name__=='__main__':
    unittest.main()
