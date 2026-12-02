import tempfile
import unittest
from pathlib import Path

from brush_presets import BrushPresetStore, brush_defaults, validate_brush, validate_tool_brush_settings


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
        settings=validate_tool_brush_settings({'Pennello':{'spacing':120,'flow':65},'Gomma':{'flow':35}})
        self.assertEqual(settings['Pennello']['spacing'],120)
        self.assertEqual(settings['Pennello']['flow'],65)
        self.assertEqual(settings['Gomma']['flow'],35)
        self.assertEqual(settings['Timbro clone']['flow'],100)
        with self.assertRaises(ValueError):validate_brush({'flow':0})


if __name__ == '__main__':
    unittest.main()
