import unittest
from unittest.mock import patch

from PIL import Image

from automation import automate_layer
from editor import Document, Layer


class AutomationSequenceTests(unittest.TestCase):
    def test_selected_step_order_changes_the_result(self):
        layer = Layer("test", Image.new("RGBA", (2, 1), (255, 0, 0, 255)))
        initial_selection = Image.new("L", (2, 1))
        initial_selection.putdata([255, 0])
        steps = {
            key: False
            for key in (
                "recognize",
                "invert_first",
                "delete_first",
                "select_layer",
                "invert_second",
                "expand_enabled",
                "delete_second",
                "repeat_cleanup",
            )
        }
        steps.update(delete_first=True, select_layer=True)
        settings = {
            "steps": steps,
            "step_order": ["select_layer", "delete_first"],
            "first_count": 1,
            "second_count": 1,
            "expand": 0,
            "clean": False,
        }

        _, selection, pixels, _ = automate_layer(
            layer, (2, 1), None, settings, initial_selection=initial_selection,
            prepared_mask=Image.new("L", (2, 1), 255),
        )

        self.assertEqual(list(pixels.getchannel("A").getdata()), [0, 0])
        self.assertEqual(list(selection.getdata()), [255, 255])

    def test_repeat_expansion_then_cancellation_runs_in_that_order_each_cycle(self):
        layer = Layer("test", Image.new("RGBA", (4, 1), (255, 0, 0, 255)))
        initial_selection = Image.new("L", (4, 1))
        initial_selection.putdata([0, 255, 0, 0])
        calls = []
        original_resize = Document.resize_selection
        original_delete = Document.delete

        def resize(document, pixels, flatten=False):
            calls.append(("expand", pixels, flatten))
            return original_resize(document, pixels, flatten)

        def delete(document):
            calls.append(("delete",))
            return original_delete(document)

        settings = {
            "workflow": [{"id": "recognize", "action": "recognize", "enabled": False},
                         {"id": "repeat", "action": "repeat_cleanup", "enabled": True,
                          "count": 2, "amount": 0.6, "flatten": True}],
            "steps": {"recognize": False},
            "expand": 0,
            "mask": [0, 255, 0, 0, 0, 0],
            "clean": False,
        }

        with patch.object(Document, "resize_selection", resize), patch.object(Document, "delete", delete):
            automate_layer(layer, (4, 1), None, settings, initial_selection=initial_selection,
                           prepared_mask=initial_selection)

        self.assertEqual(calls, [("expand", 0.6, True), ("delete",),
                                 ("expand", 0.6, True), ("delete",)])

    def test_contract_uses_negative_selection_expansion(self):
        layer = Layer("test", Image.new("RGBA", (2, 1), (255, 0, 0, 255)))
        initial_selection = Image.new("L", (2, 1), 255)
        calls = []
        original_resize = Document.resize_selection

        def resize(document, pixels, flatten=False):
            calls.append(pixels)
            return original_resize(document, pixels, flatten)

        settings = {
            "workflow": [{"id": "recognize", "action": "recognize", "enabled": False},
                         {"id": "contract", "action": "contract", "enabled": True}],
            "steps": {"recognize": False},
            "expand": 0.4,
            "selection_flatten": False,
            "mask": [0, 255, 0, 0, 0, 0],
            "clean": False,
        }

        with patch.object(Document, "resize_selection", resize):
            automate_layer(layer, (2, 1), None, settings, initial_selection=initial_selection,
                           prepared_mask=initial_selection)

        self.assertEqual(calls, [-0.4])


if __name__ == "__main__":
    unittest.main()
