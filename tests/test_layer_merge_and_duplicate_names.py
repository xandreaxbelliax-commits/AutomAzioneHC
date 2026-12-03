import unittest

from PIL import Image

from editor import Document,Layer


class LayerMergeAndDuplicateNameTests(unittest.TestCase):
    def test_duplicate_names_increment_without_repeating_copy_suffix(self):
        document=Document(Image.new('RGBA',(1,1),(255,0,0,255)))

        document.duplicate_layers([0])
        document.duplicate_layers([0])
        document.duplicate_layers([1])

        self.assertEqual(
            sorted(layer.name for layer in document.layers),
            ['Foto','Foto copia','Foto copia 2','Foto copia 3'],
        )

    def test_merge_up_composites_selected_layer_with_the_layer_above(self):
        document=Document(Image.new('RGBA',(1,1),(255,0,0,255)))
        document.layers.append(Layer('Davanti',Image.new('RGBA',(1,1),(0,0,255,255))))
        document.active=0

        document.merge_up()

        self.assertEqual(len(document.layers),1)
        self.assertEqual(document.layer.name,'Foto')
        self.assertEqual(document.layer.pixels.getpixel((0,0)),(0,0,255,255))

    def test_merge_up_reports_when_no_layer_is_above(self):
        document=Document(Image.new('RGBA',(1,1),(255,0,0,255)))
        document.active=0

        with self.assertRaisesRegex(ValueError,'Non esiste un livello sopra'):
            document.merge_up()


if __name__=='__main__':
    unittest.main()
