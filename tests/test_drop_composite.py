import unittest

import numpy as np
from PIL import Image

from editor import Document, Layer


class DroppedLayerCompositeTests(unittest.TestCase):
    def test_precomposite_matches_committed_layers_without_mutating_document(self):
        document = Document(Image.new('RGBA', (24, 18), (25, 60, 110, 255)))
        document.layer.name = 'Sfondo'
        selection = Image.new('L', document.size, 173)
        document.selection = selection
        added = [
            Layer('Ombra', Image.new('RGBA', (13, 12), (220, 45, 30, 128)), 6, 3, True, opacity=73),
            Layer('Dettaglio', Image.new('RGBA', (10, 9), (40, 210, 75, 192)), 16, 12, True),
            Layer('Nascosto', Image.new('RGBA', (8, 8), (0, 0, 0, 255)), 0, 0, False),
        ]
        original_layers = tuple(document.layers)
        original_state = (document.active, document.selection, len(document.history),
                          document.revision, document.composition_revision)

        base = document.composite_for_display()
        base_pixels = base.tobytes()
        prepared = document.composite_with_inserted_layers(added, 1)
        prepared_region = document.composite_with_inserted_layers_region(added, 1, base)

        np.testing.assert_array_equal(np.asarray(prepared_region), np.asarray(prepared))
        self.assertEqual(base.tobytes(), base_pixels)
        self.assertEqual(tuple(document.layers), original_layers)
        self.assertEqual((document.active, document.selection, len(document.history),
                          document.revision, document.composition_revision), original_state)

        document.add_layers(added)
        np.testing.assert_array_equal(np.asarray(prepared), np.asarray(document.composite()))


if __name__ == '__main__':
    unittest.main()
