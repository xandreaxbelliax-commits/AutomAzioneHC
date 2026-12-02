import unittest

import numpy as np
from PIL import Image

from editor import Document


class SoftBrushStrokeTests(unittest.TestCase):
    def _draw(self, segmented, erase=False, opacity=100, tip='Rotonda', spacing=0, flow=100):
        size = (100, 64)
        background = (30, 90, 150, 255) if erase else (0, 0, 0, 0)
        document = Document(Image.new("RGBA", size, background))
        if segmented:
            base = document.layer.pixels
            document.checkpoint()
            document.layer.pixels = base.copy()
            state = {"base": base, "coverage": {}, "tile_size": 32, "spacing_residual": 0.0, "dab_count": 0}
            for x in range(21, 81):
                document.paint((x, 32), 10, erase=erase, previous=(x - 1, 32),
                               opacity=opacity, hardness=0, color="#ff0000",
                               inplace=True, stroke_state=state, tip=tip, spacing=spacing, flow=flow)
        else:
            document.paint((80, 32), 10, erase=erase, previous=(20, 32),
                           opacity=opacity, hardness=0, color="#ff0000", tip=tip, spacing=spacing, flow=flow)
        return np.asarray(document.layer.pixels)

    def test_soft_brush_is_independent_of_mouse_event_density(self):
        one_segment = self._draw(False)
        many_segments = self._draw(True)
        self.assertLessEqual(int(np.abs(many_segments.astype(np.int16) - one_segment).max()), 1)

    def test_soft_eraser_is_independent_of_mouse_event_density(self):
        one_segment = self._draw(False, erase=True, opacity=65)
        many_segments = self._draw(True, erase=True, opacity=65)
        self.assertLessEqual(int(np.abs(many_segments.astype(np.int16) - one_segment).max()), 1)

    def test_zero_hardness_keeps_a_visible_edge_gradient(self):
        pixels = self._draw(True)
        alpha = pixels[:, :, 3]
        edge_profile = [int(alpha[32 - offset, 50]) for offset in range(0, 11)]
        self.assertGreater(edge_profile[1], edge_profile[3])
        self.assertGreater(edge_profile[3], edge_profile[6])
        self.assertEqual(edge_profile[10], 0)

    def test_square_tip_fills_corners_that_round_tip_leaves_empty(self):
        round_doc = Document(Image.new('RGBA', (48, 48), (0, 0, 0, 0)))
        square_doc = Document(Image.new('RGBA', (48, 48), (0, 0, 0, 0)))
        round_doc.paint((24, 24), 10, erase=False, hardness=100, color='#ff0000', tip='Rotonda')
        square_doc.paint((24, 24), 10, erase=False, hardness=100, color='#ff0000', tip='Quadrata')
        self.assertEqual(round_doc.layer.pixels.getpixel((14, 14))[3], 0)
        self.assertEqual(square_doc.layer.pixels.getpixel((14, 14))[3], 255)

    def test_diamond_tip_cuts_diagonal_corners(self):
        diamond=Document(Image.new('RGBA',(48,48),(0,0,0,0)))
        round_doc=Document(Image.new('RGBA',(48,48),(0,0,0,0)))
        diamond.paint((24,24),10,erase=False,hardness=100,color='#ff0000',tip='Diamante')
        round_doc.paint((24,24),10,erase=False,hardness=100,color='#ff0000',tip='Rotonda')
        self.assertEqual(diamond.layer.pixels.getpixel((31,29))[3],0)
        self.assertEqual(round_doc.layer.pixels.getpixel((31,29))[3],255)

    def test_soft_square_stroke_is_independent_of_mouse_event_density(self):
        one_segment = self._draw(False, tip='Quadrata')
        many_segments = self._draw(True, tip='Quadrata')
        self.assertLessEqual(int(np.abs(many_segments.astype(np.int16) - one_segment).max()), 1)

    def test_large_spacing_creates_separate_dabs_and_zero_keeps_continuous_stroke(self):
        def draw(spacing):
            document = Document(Image.new('RGBA', (96, 48), (0, 0, 0, 0)))
            base = document.layer.pixels
            state = {'base': base, 'coverage': {}, 'tile_size': 32, 'spacing_residual': 0.0, 'dab_count': 0}
            document.paint((70, 24), 5, previous=(10, 24), erase=False, opacity=100,
                           hardness=100, color='#ff0000', stroke_state=state, spacing=spacing)
            return document.layer.pixels
        separated=draw(200);continuous=draw(0)
        self.assertEqual(separated.getpixel((40,24))[3],0)
        self.assertEqual(continuous.getpixel((40,24))[3],255)

    def test_spacing_is_independent_of_pointer_event_density(self):
        one_segment=self._draw(False,spacing=120)
        many_segments=self._draw(True,spacing=120)
        self.assertLessEqual(int(np.abs(many_segments.astype(np.int16)-one_segment).max()),1)

    def test_flow_accumulates_inside_one_stroke(self):
        document=Document(Image.new('RGBA',(48,48),(0,0,0,0)))
        base=document.layer.pixels;document.layer.pixels=base.copy()
        state={'base':base,'coverage':{},'tile_size':32,'spacing_residual':0.0,'dab_count':0}
        for _ in range(2):
            document.paint((24,24),8,previous=(24,24),erase=False,opacity=100,flow=25,
                           hardness=100,color='#ff0000',inplace=True,stroke_state=state)
        self.assertGreaterEqual(document.layer.pixels.getpixel((24,24))[3],110)

    def test_pathological_long_spacing_segment_falls_back_to_continuous_rasterizer(self):
        document=Document(Image.new('RGBA',(6000,64),(0,0,0,0)))
        base=document.layer.pixels
        state={'base':base,'coverage':{},'tile_size':32,'spacing_residual':0.0,'dab_count':0,'dab_work':0}
        document.paint((5000,32),10,previous=(20,32),erase=False,opacity=100,hardness=100,
                       color='#ff0000',stroke_state=state,spacing=1)
        self.assertTrue(state['spacing_degraded'])
        self.assertEqual(state['dab_count'],0)
        self.assertEqual(document.layer.pixels.getpixel((2500,32))[3],255)


if __name__ == "__main__":
    unittest.main()
