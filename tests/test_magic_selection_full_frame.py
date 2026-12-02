import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from editor import Document


class FullFrameMagicSelectionTests(unittest.TestCase):
    def test_full_canvas_color_match_skips_redundant_full_size_copies(self):
        source = Image.new('RGBA', (320, 180), (230, 230, 230, 255))
        doc = Document.from_owned_image(source)

        with patch.object(Image.Image, 'crop', side_effect=AssertionError('full-frame path must not crop')):
            changed = doc.magic_selection((160, 90), tolerance=0, contiguous=False,
                                          mode='replace', checkpoint=True)

        self.assertTrue(changed)
        self.assertEqual(np.asarray(doc.selection).shape, (180, 320))
        self.assertTrue(np.all(np.asarray(doc.selection) == 255))
        self.assertIsNot(doc.selection, doc._wand_match[1])
        self.assertTrue(doc.undo())
        self.assertIsNone(doc.selection)


if __name__ == '__main__':
    unittest.main()
