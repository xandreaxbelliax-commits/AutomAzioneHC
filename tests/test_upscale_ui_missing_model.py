import unittest

from upscale_ui import _route_missing_model_to_component


class UpscaleMissingModelTests(unittest.TestCase):
    def test_missing_managed_model_closes_upscale_and_opens_focused_component_manager(self):
        events = []

        class Studio:
            def open_component_manager(self, component_id=None):
                events.append(("manager", component_id))

        _route_missing_model_to_component(
            Studio(),
            lambda: events.append(("close", None)),
            "upscale-real-hat-sharper",
        )

        self.assertEqual(
            events,
            [("close", None), ("manager", "upscale-real-hat-sharper")],
        )

    def test_missing_realesrgan_opens_its_focused_component_card(self):
        events = []

        class Studio:
            def open_component_manager(self, component_id=None):
                events.append(("manager", component_id))

        _route_missing_model_to_component(
            Studio(),
            lambda: events.append(("close", None)),
            "upscale-realesrgan-ncnn",
        )

        self.assertEqual(
            events,
            [("close", None), ("manager", "upscale-realesrgan-ncnn")],
        )


if __name__ == "__main__":
    unittest.main()
