import unittest

from PIL import Image

from editor import Document, Layer


class CountingLayers(list):
    def __init__(self, values):
        super().__init__(values)
        self.iterations = 0

    def __iter__(self):
        self.iterations += 1
        return super().__iter__()


class SelectionHistoryTests(unittest.TestCase):
    def test_selection_checkpoint_does_not_copy_or_iterate_layers(self):
        document = Document(Image.new('RGBA', (8, 8)))
        document.layers = CountingLayers([
            Layer(f'Layer {index}', Image.new('RGBA', (1, 1)), identity=f'layer:{index}')
            for index in range(2000)
        ])
        document.layers.iterations = 0

        document.checkpoint_selection()

        self.assertIsNone(document.history[-1][0])
        self.assertEqual(document.layers.iterations, 0)

    def test_selection_undo_preserves_layer_edits_undone_afterward(self):
        document = Document(Image.new('RGBA', (8, 8)))
        layer = document.layer
        before = Image.new('L', document.size, 10)
        after = Image.new('L', document.size, 200)
        document.selection = before

        document.checkpoint_selection()
        document.selection = after
        document.changed(composition=False)
        document.checkpoint()
        layer.x = 3
        document.changed()

        self.assertTrue(document.undo())
        self.assertEqual(document.layer.x, 0)
        self.assertIs(document.selection, after)
        composition_revision = document.composition_revision
        self.assertTrue(document.undo())
        self.assertIs(document.selection, before)
        self.assertEqual(document.layer.x, 0)
        self.assertEqual(document.composition_revision, composition_revision)


if __name__ == '__main__':
    unittest.main()
