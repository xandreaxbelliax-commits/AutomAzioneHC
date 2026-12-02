import tempfile
import unittest
from pathlib import Path
import zipfile

from PIL import Image

from editor import Document
from project_format import PROJECT_EXTENSION, is_project_file


class ProjectFormatTests(unittest.TestCase):
    def test_current_and_legacy_project_extensions_are_recognized(self):
        self.assertEqual(PROJECT_EXTENSION, '.aahc')
        self.assertTrue(is_project_file('scene.aahc'))
        self.assertTrue(is_project_file('scene.AAHC'))
        self.assertTrue(is_project_file('scene.scontorno'))
        self.assertFalse(is_project_file('scene.png'))

    def test_document_round_trips_with_the_new_extension(self):
        document = Document(Image.new('RGBA', (7, 5), (20, 40, 60, 255)))
        document.layer.name = 'Livello prova'
        document.layer.x = 3

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f'progetto{PROJECT_EXTENSION}'
            document.save(path)
            loaded, _settings = Document.load(path)

        self.assertEqual(loaded.size, (7, 5))
        self.assertEqual(loaded.layer.name, 'Livello prova')
        self.assertEqual(loaded.layer.x, 3)
        self.assertEqual(loaded.layer.pixels.getpixel((2, 2)), (20, 40, 60, 255))

    def test_both_project_formats_embed_a_composite_thumbnail(self):
        document = Document(Image.new('RGBA', (7, 5), (20, 40, 60, 255)))

        with tempfile.TemporaryDirectory() as directory:
            for extension in (PROJECT_EXTENSION, '.scontorno'):
                path = Path(directory) / f'progetto{extension}'
                document.save(path)
                with zipfile.ZipFile(path) as archive:
                    self.assertIn('thumbnail.png', archive.namelist())
                    with archive.open('thumbnail.png') as preview_stream:
                        with Image.open(preview_stream) as thumbnail:
                            self.assertEqual(thumbnail.size, document.size)
                            self.assertEqual(thumbnail.getpixel((2, 2)), (20, 40, 60, 255))

    def test_shell_thumbnail_refresh_accepts_both_project_extensions(self):
        helper = Path(__file__).parents[1] / 'shell_preview' / 'Refresh-Thumbnail.cs'
        source = helper.read_text(encoding='utf-8')

        self.assertIn('".aahc"', source)
        self.assertIn('".scontorno"', source)


if __name__ == '__main__':
    unittest.main()
