import tempfile
import unittest
from pathlib import Path

from PIL import Image

from editor import Document
from engine import load_image


class ImageLoadingTests(unittest.TestCase):
    def test_load_image_is_detached_after_source_file_closes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source.png'
            Image.new('RGBA', (19, 13), (12, 34, 56, 78)).save(path)

            loaded = load_image(path)
            path.unlink()

        self.assertEqual(loaded.mode, 'RGBA')
        self.assertEqual(loaded.size, (19, 13))
        self.assertEqual(loaded.getpixel((7, 8)), (12, 34, 56, 78))

    def test_owned_image_skips_the_document_copy_but_default_constructor_keeps_copying(self):
        owned = Image.new('RGBA', (11, 7), (20, 40, 60, 255))
        adopted = Document.from_owned_image(owned)
        self.assertIs(adopted.layer.pixels, owned)

        shared_input = Image.new('RGBA', (11, 7), (20, 40, 60, 255))
        independent = Document(shared_input)
        self.assertIsNot(independent.layer.pixels, shared_input)
        shared_input.putpixel((0, 0), (255, 0, 0, 255))
        self.assertEqual(independent.layer.pixels.getpixel((0, 0)), (20, 40, 60, 255))

    def test_owned_non_rgba_image_is_converted_once(self):
        source = Image.new('RGB', (9, 5), (90, 80, 70))
        document = Document.from_owned_image(source)
        self.assertEqual(document.layer.pixels.mode, 'RGBA')
        self.assertEqual(document.layer.pixels.getpixel((2, 3)), (90, 80, 70, 255))
        self.assertIsNot(document.layer.pixels, source)


if __name__ == '__main__':
    unittest.main()
