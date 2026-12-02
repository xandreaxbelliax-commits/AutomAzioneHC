import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from video_tools import _atomic_png


class AtomicPngTests(unittest.TestCase):
    def test_atomic_png_uses_fast_lossless_compression_for_rgba_and_masks(self):
        original_save = Image.Image.save
        options = []

        def record_save(image, path, *args, **kwargs):
            options.append(dict(kwargs))
            return original_save(image, path, *args, **kwargs)

        with tempfile.TemporaryDirectory() as temporary:
            for name, image in (
                ('layer.png', Image.new('RGBA', (17, 13), (21, 45, 89, 123))),
                ('mask.png', Image.new('L', (17, 13), 73)),
            ):
                expected = image.tobytes()
                target = Path(temporary) / name
                with patch.object(Image.Image, 'save', new=record_save):
                    _atomic_png(image, target)
                with Image.open(target) as saved:
                    self.assertEqual(saved.mode, image.mode)
                    self.assertEqual(saved.size, image.size)
                    self.assertEqual(saved.tobytes(), expected)
                self.assertFalse(target.with_suffix('.png.tmp').exists())

        self.assertEqual([entry.get('compress_level') for entry in options], [3, 3])


if __name__ == '__main__':
    unittest.main()
