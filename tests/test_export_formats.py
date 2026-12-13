import io
import re
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from export_formats import save_export, save_gif_animation


class ImageExportTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new('RGBA', (3, 2), (220, 30, 80, 255))
        self.image.putpixel((0, 0), (12, 150, 210, 0))
        self.image.putpixel((1, 0), (10, 40, 90, 127))
        self.image.putpixel((2, 0), (30, 70, 110, 128))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def _path(self, name):
        return Path(self.temp.name) / name

    def test_lossless_formats_preserve_dimensions_and_alpha(self):
        for mode, name in (('PNG trasparente', 'alpha.png'), ('TIFF', 'alpha.tif'), ('WebP', 'alpha.webp')):
            with self.subTest(mode=mode):
                path = save_export(self.image, self._path(name), mode)
                with Image.open(path) as decoded:
                    pixels = decoded.convert('RGBA')
                    self.assertEqual(pixels.size, self.image.size)
                    self.assertEqual(pixels.getpixel((0, 0))[3], 0)
                    self.assertEqual(pixels.getpixel((2, 0))[3], 128)
                    self.assertEqual(pixels.getpixel((0, 1)), self.image.getpixel((0, 1)))

    def test_white_exports_are_opaque(self):
        for mode, name in (('PNG su bianco', 'white.png'), ('JPEG su bianco', 'white.jpg'), ('BMP', 'white.bmp')):
            with self.subTest(mode=mode):
                path = save_export(self.image, self._path(name), mode)
                with Image.open(path) as decoded:
                    self.assertNotIn('A', decoded.getbands())
                    self.assertEqual(decoded.size,self.image.size)
                    white = decoded.convert('RGB').getpixel((0, 0))
                    if mode == 'JPEG su bianco':
                        self.assertTrue(all(channel >= 248 for channel in white), white)
                        color=decoded.convert('RGB').getpixel((0,1))
                        self.assertLess(max(abs(actual-expected) for actual,expected in zip(color,(220,30,80))),8)
                    else:
                        self.assertEqual(white, (255, 255, 255))

    def test_gif_thresholds_alpha_and_is_a_single_frame(self):
        path = save_export(self.image, self._path('single.gif'), 'GIF')
        with Image.open(path) as decoded:
            self.assertEqual(decoded.n_frames, 1)
            self.assertEqual(decoded.info.get('transparency'), 0)
            rgba = decoded.convert('RGBA')
            self.assertEqual(rgba.getpixel((0, 0))[3], 0)
            self.assertEqual(rgba.getpixel((1, 0))[3], 0)
            self.assertEqual(rgba.getpixel((2, 0))[3], 255)

    def test_animated_gif_keeps_frame_count_and_duration(self):
        second = Image.new('RGBA', self.image.size, (25, 210, 65, 255))
        second.putpixel((0, 0), (0, 0, 0, 0))
        path = self._path('animation.gif')
        count = save_gif_animation((self.image, second), path, duration_ms=80)
        self.assertEqual(count, 2)
        with Image.open(path) as decoded:
            self.assertEqual(decoded.n_frames, 2)
            self.assertEqual(decoded.info.get('duration'), 80)
            first_color = decoded.convert('RGBA').getpixel((1, 1))
            decoded.seek(1)
            next_color = decoded.convert('RGBA').getpixel((1, 1))
            self.assertNotEqual(first_color, next_color)

    def test_pdf_is_a_valid_single_page_flattened_document(self):
        path = save_export(self.image, self._path('flat.pdf'), 'PDF')
        data = path.read_bytes()
        self.assertTrue(data.startswith(b'%PDF-'))
        self.assertIn(b'/Count 1', data)
        media_box = re.search(rb'/MediaBox \[ 0 0 ([0-9.]+) ([0-9.]+) \]', data)
        self.assertIsNotNone(media_box)
        self.assertEqual((float(media_box.group(1)), float(media_box.group(2))), (3.0, 2.0))
        image_header = re.search(rb'/Subtype /Image.*?/Length (\d+)\n>>stream\n', data, re.DOTALL)
        self.assertIsNotNone(image_header)
        start = image_header.end()
        embedded = Image.open(io.BytesIO(data[start:start + int(image_header.group(1))])).convert('RGB')
        self.assertTrue(all(channel >= 250 for channel in embedded.getpixel((0, 0))))
        self.assertTrue(data.rstrip().endswith(b'%%EOF'))

    def test_export_warning_describes_pdf_flattening_and_white_background(self):
        from export_formats import export_warning
        warning = export_warning('PDF', layers=2)
        self.assertIn('livelli verranno appiattiti', warning)
        self.assertIn('trasparenza verrà sostituita con il bianco', warning)
        self.assertIn('Il PDF rasterizza l’immagine', warning)
        self.assertIn('compressione JPEG con perdita', warning)
        self.assertEqual(warning.count('\n'), 2, warning)

    def test_jpeg_warning_explains_lossy_compression(self):
        from export_formats import export_warning
        warning=export_warning('JPEG su bianco')
        self.assertIn('trasparenza verrà sostituita con il bianco',warning)
        self.assertIn('compressione con perdita',warning)

    def test_hidden_layers_are_reported_before_flat_export(self):
        from export_formats import export_warning
        warning=export_warning('PNG trasparente',layers=2,visible_layers=1)
        self.assertIn('livelli verranno appiattiti',warning)

    def test_export_rejects_mismatched_extension(self):
        with self.assertRaisesRegex(ValueError, 'richiede l’estensione'):
            save_export(self.image, self._path('wrong.jpg'), 'PNG trasparente')


if __name__ == '__main__':
    unittest.main()
