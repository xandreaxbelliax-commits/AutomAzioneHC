import sys
import unittest
from unittest.mock import patch

import layer_documents


class PackagedLaunchPathTests(unittest.TestCase):
    def test_new_document_window_relaunches_the_frozen_executable(self):
        with patch.object(layer_documents.sys, "frozen", True, create=True), \
             patch.object(layer_documents.sys, "executable", r"C:\Apps\AutomAzioneHC\AutomAzioneHC.exe"):
            command = layer_documents._new_window_command(r"C:\Temp\selected layers.scontorno")
        self.assertEqual(command, [
            r"C:\Apps\AutomAzioneHC\AutomAzioneHC.exe",
            "--nuovo-documento",
            r"C:\Temp\selected layers.scontorno",
        ])

    def test_development_launch_still_uses_python_and_app_script(self):
        with patch.object(layer_documents.sys, "frozen", False, create=True), \
             patch.object(layer_documents.sys, "executable", r"C:\Python\python.exe"), \
             patch.object(layer_documents.Path, "exists", return_value=False):
            command = layer_documents._new_window_command(r"C:\Temp\selected.scontorno")
        self.assertEqual(command[0], r"C:\Python\python.exe")
        self.assertEqual(command[1], str(layer_documents.Path(layer_documents.__file__).with_name("app.py")))
        self.assertEqual(command[-2:], ["--nuovo-documento", r"C:\Temp\selected.scontorno"])


if __name__ == "__main__":
    unittest.main()
