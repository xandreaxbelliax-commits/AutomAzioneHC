import time
import tkinter as tk
import unittest
from unittest.mock import patch

import component_manager


class ComponentManagerUiTests(unittest.TestCase):
    def test_dialog_scans_and_displays_models_without_downloading(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(lambda: root.winfo_exists() and root.destroy())
        with patch.object(component_manager, "component_status", return_value="missing"), patch(
            "external_components.urlopen", side_effect=AssertionError("dialog must not download")
        ):
            dialog = component_manager.ComponentManagerDialog(root)
            deadline = time.monotonic() + 2
            while not dialog.scan_complete and time.monotonic() < deadline:
                root.update()
                time.sleep(0.005)
            root.update_idletasks()
            self.assertTrue(dialog.scan_complete)
            self.assertEqual(len(dialog.install_buttons), len(component_manager.COMPONENTS))
            self.assertIn("upscale-realesrgan-ncnn", dialog.clarification_buttons)
            self.assertEqual(dialog.clarification_buttons["upscale-realesrgan-ncnn"].cget("text"), "Contatta autore")
            self.assertTrue(all(value.get() == "Non installato" for value in dialog.status_vars.values()))
            self.assertTrue(all(button.cget("state") == "normal" for button in dialog.install_buttons.values()))
            dialog.close()
            root.update_idletasks()

    def test_remove_buttons_are_available_only_for_present_components(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(lambda: root.winfo_exists() and root.destroy())
        installed = next(iter(component_manager.COMPONENTS))

        def status(component_id):
            return "installed" if component_id == installed else "missing"

        with patch.object(component_manager, "component_status", side_effect=status):
            dialog = component_manager.ComponentManagerDialog(root)
            deadline = time.monotonic() + 2
            while not dialog.scan_complete and time.monotonic() < deadline:
                root.update()
                time.sleep(0.005)
            root.update_idletasks()

            self.assertEqual(len(dialog.remove_buttons), len(component_manager.COMPONENTS))
            self.assertEqual(dialog.remove_buttons[installed].cget("state"), "normal")
            self.assertEqual(dialog.install_buttons[installed].cget("state"), "disabled")
            missing = next(key for key in component_manager.COMPONENTS if key != installed)
            self.assertEqual(dialog.remove_buttons[missing].cget("state"), "disabled")
            self.assertEqual(dialog.install_buttons[missing].cget("state"), "normal")

            dialog.close()
            root.update_idletasks()

    def test_confirmed_component_removal_updates_status_and_controls(self):
        class ImmediateThread:
            def __init__(self, target, **_kwargs):
                self.target = target

            def start(self):
                self.target()

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(lambda: root.winfo_exists() and root.destroy())
        installed = next(iter(component_manager.COMPONENTS))

        def status(component_id):
            return "installed" if component_id == installed else "missing"

        with patch.object(component_manager, "component_status", side_effect=status), patch(
            "component_manager.threading.Thread", ImmediateThread
        ), patch("component_manager.messagebox.askyesno", return_value=True) as confirm, patch.object(
            component_manager, "remove_component", return_value="removed model path"
        ) as remove:
            dialog = component_manager.ComponentManagerDialog(root)
            root.update()

            dialog.remove(installed)
            deadline = time.monotonic() + 2
            while dialog.active_component is not None and time.monotonic() < deadline:
                root.update()
                time.sleep(0.005)
            root.update_idletasks()

            confirm.assert_called_once()
            remove.assert_called_once_with(installed)
            self.assertEqual(dialog.component_states[installed], "missing")
            self.assertEqual(dialog.status_vars[installed].get(), "Non installato")
            self.assertEqual(dialog.install_buttons[installed].cget("state"), "normal")
            self.assertEqual(dialog.remove_buttons[installed].cget("state"), "disabled")

            dialog.close()
            root.update_idletasks()

    def test_scanned_component_can_be_installed_before_large_models_finish_scanning(self):
        class PausedThread:
            def __init__(self, *_args, **_kwargs):
                pass

            def start(self):
                pass

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(lambda: root.winfo_exists() and root.destroy())
        with patch("component_manager.threading.Thread", PausedThread):
            dialog = component_manager.ComponentManagerDialog(root)
            first = next(iter(dialog.install_buttons))
            dialog.scanned_components.add(first)
            dialog._refresh_install_buttons()
            self.assertEqual(dialog.install_buttons[first].cget("state"), "normal")
            for component_id, button in dialog.install_buttons.items():
                if component_id != first:
                    self.assertEqual(button.cget("state"), "disabled")
            dialog.close()
            root.update_idletasks()

    def test_focus_component_scrolls_to_and_highlights_its_card(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(lambda: root.winfo_exists() and root.destroy())
        with patch("component_manager.threading.Thread") as thread:
            thread.return_value.start.return_value = None
            dialog = component_manager.ComponentManagerDialog(root)
            component_id = list(dialog.card_widgets)[-1]
            with patch.object(dialog.install_buttons[component_id], "focus_set") as focus_set:
                dialog.focus_component(component_id)
                root.update()
                focus_set.assert_called_once()
            self.assertEqual(dialog.focused_component_id, component_id)
            self.assertEqual(dialog.card_widgets[component_id].cget("highlightthickness"), 3)
            dialog.close()
            root.update_idletasks()


if __name__ == "__main__":
    unittest.main()
