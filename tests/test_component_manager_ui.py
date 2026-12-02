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
            self.assertEqual(len(dialog.install_buttons), 5)
            self.assertTrue(all(value.get() == "Non installato" for value in dialog.status_vars.values()))
            self.assertTrue(all(button.cget("state") == "normal" for button in dialog.install_buttons.values()))
            dialog.close()
            root.update_idletasks()


if __name__ == "__main__":
    unittest.main()
