import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from editor import Document, Layer
from layer_styles import EFFECT_DEFAULTS, _filter, normalize_layer_effects, render_layer_styles


def shape_image():
    image = Image.new('RGBA', (9, 9), (0, 0, 0, 0))
    for y in range(3, 6):
        for x in range(3, 6):
            image.putpixel((x, y), (240, 240, 240, 255))
    return image


class LayerStylesTests(unittest.TestCase):
    def effect(self, name, **values):
        config = dict(EFFECT_DEFAULTS[name])
        config.update(enabled=True, **values)
        return {name: config}

    def test_large_spread_dilation_matches_pillow_reference_at_edges(self):
        rng = np.random.default_rng(42)
        pixels = rng.integers(0, 256, (64, 48), dtype=np.uint8)
        mask = Image.fromarray(pixels)
        radius = 12
        expected = mask.filter(ImageFilter.MaxFilter(radius * 2 + 1))

        actual = _filter(mask, radius, expand=True)

        np.testing.assert_array_equal(np.asarray(actual), np.asarray(expected))

    def test_drop_shadow_extends_beyond_layer_bounds_and_is_composited(self):
        pixels = shape_image()
        effects = self.effect('drop_shadow', color='#ff0000', opacity=100,
                              size=0, distance=3, angle=0)
        styled, padding = render_layer_styles(pixels, effects)

        self.assertGreater(padding, 0)
        self.assertGreater(styled.getpixel((padding + 7, padding + 4))[3], 0)
        document = Document(Image.new('RGBA', (18, 12), (0, 0, 0, 0)))
        document.layers = [Layer('Shape', pixels, x=2, y=1, effects=effects)]
        composite = document.composite()
        self.assertEqual(composite.getpixel((2 + 3 + 3, 1 + 4))[0], 255)
        self.assertGreater(composite.getpixel((2 + 7, 1 + 4))[3], 0)

    def test_outer_glow_adds_color_outside_while_inner_glow_stays_inside(self):
        pixels = shape_image()
        glow, padding = render_layer_styles(
            pixels, self.effect('outer_glow', color='#00ff00', opacity=100, size=2))
        outside = glow.getpixel((padding + 2, padding + 4))
        self.assertGreater(outside[1], outside[0])
        self.assertGreater(outside[3], 0)

        inner, inner_padding = render_layer_styles(
            pixels, self.effect('inner_glow', color='#00ff00', opacity=100, size=2))
        self.assertEqual(inner_padding, 0)
        self.assertGreater(inner.getpixel((4, 4))[1], inner.getpixel((4, 4))[0])
        self.assertEqual(inner.getpixel((0, 0))[3], 0)

    def test_inner_shadow_preserves_transparency_and_stroke_supports_placement(self):
        pixels = shape_image()
        inner_shadow, _ = render_layer_styles(
            pixels, self.effect('inner_shadow', color='#000000', opacity=100,
                                size=2, distance=2, angle=0))
        self.assertEqual(inner_shadow.getpixel((0, 0))[3], 0)
        self.assertLess(inner_shadow.getpixel((3, 4))[0], pixels.getpixel((3, 4))[0])

        outside, pad = render_layer_styles(
            pixels, self.effect('stroke', color='#ff00ff', opacity=100, size=2,
                                position='outside'))
        self.assertGreater(pad, 0)
        self.assertEqual(outside.getpixel((pad + 2, pad + 4))[:3], (255, 0, 255))

        inside, inside_pad = render_layer_styles(
            pixels, self.effect('stroke', color='#ff00ff', opacity=100, size=2,
                                position='inside'))
        self.assertEqual(inside_pad, 0)
        self.assertEqual(inside.getpixel((3, 4))[:3], (255, 0, 255))

    def test_color_and_gradient_overlays_preserve_source_alpha(self):
        pixels = shape_image()
        color, _ = render_layer_styles(
            pixels, self.effect('color_overlay', color='#ff0000', opacity=100))
        self.assertEqual(color.getpixel((4, 4)), (255, 0, 0, 255))
        self.assertEqual(color.getpixel((0, 0))[3], 0)

        gradient, _ = render_layer_styles(
            pixels, self.effect('gradient_overlay', color='#ff0000', end_color='#0000ff',
                                opacity=100, angle=0))
        left, right = gradient.getpixel((3, 4)), gradient.getpixel((5, 4))
        self.assertGreater(left[0], left[2])
        self.assertGreater(right[2], right[0])
        self.assertEqual(gradient.getpixel((4, 4))[3], pixels.getpixel((4, 4))[3])

    def test_pattern_bevel_and_satin_have_distinct_visible_results(self):
        pixels = Image.new('RGBA', (24, 16), (0, 0, 0, 0))
        for y in range(2, 14):
            for x in range(2, 22):
                pixels.putpixel((x, y), (120, 120, 120, 255))
        pattern, _ = render_layer_styles(
            pixels, self.effect('pattern_overlay', opacity=100, pattern='stripes', scale=25))
        self.assertNotEqual(pattern.getpixel((5, 7))[:3], pattern.getpixel((8, 7))[:3])

        bevel, _ = render_layer_styles(pixels, self.effect('bevel', opacity=100, size=3, angle=45))
        satin, _ = render_layer_styles(pixels, self.effect('satin', opacity=100, size=4))
        self.assertNotEqual(bevel.tobytes(), pixels.tobytes())
        self.assertNotEqual(satin.tobytes(), pixels.tobytes())

    def test_styles_are_normalized_and_project_save_load_keeps_them(self):
        effects = normalize_layer_effects({
            'drop_shadow': {'enabled': True, 'color': '#aabbcc', 'opacity': 160,
                            'size': -4, 'distance': 9, 'angle': 370},
            'unknown': {'enabled': True},
        })
        self.assertEqual(set(effects), {'drop_shadow'})
        self.assertEqual(effects['drop_shadow']['opacity'], 100)
        self.assertEqual(effects['drop_shadow']['size'], 0)
        self.assertEqual(effects['drop_shadow']['angle'], 10)

        document = Document(Image.new('RGBA', (9, 9), (0, 0, 0, 0)))
        document.layers = [Layer('Styled', shape_image(), effects={
            **self.effect('drop_shadow', size=4),
            **self.effect('outer_glow', color='#00ffff', size=6),
            **self.effect('bevel', size=3),
            **self.effect('pattern_overlay', pattern='dots'),
        })]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'styles.aahc'
            document.save(path)
            loaded, _ = Document.load(path)
            self.assertEqual(loaded.layer.effects, document.layer.effects)
            with zipfile.ZipFile(path) as archive:
                meta = json.loads(archive.read('project.json'))
        self.assertEqual(meta['layers'][0]['effects'], document.layer.effects)
        self.assertEqual(loaded.composite().size, (9, 9))


if __name__ == '__main__':
    unittest.main()
