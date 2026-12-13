import math
import unittest

import numpy as np
from PIL import Image

from editor import (Document, brush_stroke_needs_coverage_state, brush_tip_outline,
                    calligraphic_tip_coverage, stabilize_brush_point)
from brush_presets import QUICK_BRUSH_PRESETS, render_brush_preview, validate_brush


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

    def test_hard_brush_uses_stroke_coverage_for_partial_opacity(self):
        def draw(segmented, coverage_state):
            document = Document(Image.new('RGBA', (100, 64), (0, 0, 0, 0)))
            base = document.layer.pixels
            document.checkpoint()
            document.layer.pixels = base.copy()
            state = ({'base': base, 'coverage': {}, 'tile_size': 32,
                      'spacing_residual': 0.0, 'dab_count': 0, 'dab_work': 0}
                     if coverage_state else None)
            document.paint((20, 32), 10, erase=False, opacity=40, hardness=100, color='#ff0000',
                           inplace=True, stroke_state=state)
            points = range(21, 81) if segmented else (80,)
            previous = (20, 32)
            for x in points:
                document.paint((x, 32), 10, previous=previous, erase=False, opacity=40, hardness=100,
                               color='#ff0000', inplace=True, stroke_state=state)
                previous = (x, 32)
            return np.asarray(document.layer.pixels)

        self.assertTrue(brush_stroke_needs_coverage_state('Graduale', 100, 0, 100, 40))
        one_event = draw(False, True)
        many_events_without_state = draw(True, False)
        many_events_with_state = draw(True, True)
        self.assertGreater(int(np.abs(many_events_without_state.astype(np.int16) - one_event).max()), 1)
        self.assertLessEqual(int(np.abs(many_events_with_state.astype(np.int16) - one_event).max()), 1)

    def test_hard_full_opacity_brush_keeps_antialiased_edges_from_smearing(self):
        edge = 'Graduale'
        hardness = 100
        opacity = 100
        flow = 100
        spacing = 0
        self.assertTrue(brush_stroke_needs_coverage_state(edge, hardness, spacing, flow, opacity))

        def draw(segmented):
            document = Document(Image.new('RGBA', (100, 64), (0, 0, 0, 0)))
            base = document.layer.pixels
            document.layer.pixels = base.copy()
            state = ({'base': base, 'coverage': {}, 'tile_size': 32,
                      'spacing_residual': 0.0, 'dab_count': 0, 'dab_work': 0}
                     if brush_stroke_needs_coverage_state(edge, hardness, spacing, flow, opacity)
                     else None)
            document.paint((20, 32), 10, erase=False, opacity=opacity, hardness=hardness,
                           color='#000000', inplace=True, stroke_state=state)
            points = range(21, 81) if segmented else (80,)
            for x in points:
                previous = (20, 32) if not segmented else (x - 1, 32)
                document.paint((x, 32), 10, previous=previous, erase=False,
                               opacity=opacity, hardness=hardness, color='#000000',
                               inplace=True, stroke_state=state)
            return np.asarray(document.layer.pixels)

        one_event = draw(False)
        many_events = draw(True)
        self.assertLessEqual(int(np.abs(many_events.astype(np.int16) - one_event).max()), 1)

    def test_antialiased_strokes_use_coverage_even_at_full_opacity_and_hardness(self):
        self.assertTrue(brush_stroke_needs_coverage_state('Graduale', 100, 0, 100, 65))
        self.assertTrue(brush_stroke_needs_coverage_state('Graduale', 100, 0, 100, 100))
        self.assertTrue(brush_stroke_needs_coverage_state('Netto', 100, 0, 100, 100))

    def test_calligraphic_tip_has_a_slanted_elliptical_footprint(self):
        document = Document(Image.new('RGBA', (41, 41), (0, 0, 0, 0)))
        document.paint((20, 20), 10, erase=False, opacity=100, hardness=100,
                       color='#ffffff', tip='Calligrafica')

        self.assertEqual(document.layer.pixels.getpixel((26, 26))[3], 255)
        self.assertGreater(document.layer.pixels.getpixel((27, 27))[3], 0)
        self.assertLess(document.layer.pixels.getpixel((27, 27))[3], 255)
        self.assertEqual(document.layer.pixels.getpixel((27, 20))[3], 0)

    def test_calligraphic_tip_antialiases_minor_axis_in_pixel_space(self):
        # A 10 px nib has a 3.5 px minor radius. Coverage should fade across
        # roughly one real pixel there, not 0.35 px as when scaled by major radius.
        alpha = calligraphic_tip_coverage(0.0, 3.8, radius=10, hardness=100)
        self.assertGreater(float(alpha), 0.0)
        self.assertLess(float(alpha), 0.5)

    def test_brush_stabilization_is_bounded_and_zero_preserves_pointer(self):
        previous=(10.0,20.0);target=(30.0,40.0)
        self.assertEqual(stabilize_brush_point(previous,target,0),target)
        mild=stabilize_brush_point(previous,target,25)
        strong=stabilize_brush_point(previous,target,100)
        self.assertGreater(mild[0],strong[0])
        self.assertGreater(mild[1],strong[1])
        self.assertEqual(stabilize_brush_point(None,target,100),target)

    def test_brush_cursor_outlines_match_each_tip_and_square_follows_stroke(self):
        round_kind,round_box=brush_tip_outline('Rotonda',20,30,10)
        square_kind,square=brush_tip_outline('Quadrata',20,30,10,angle=0)
        angled_kind,angled=brush_tip_outline('Quadrata',20,30,10,angle=math.pi/4)
        diamond_kind,diamond=brush_tip_outline('Diamante',20,30,10)
        calligraphy_kind,calligraphy=brush_tip_outline('Calligrafica',20,30,10)
        self.assertEqual((round_kind,round_box),('oval',(10.0,20.0,30.0,40.0)))
        self.assertEqual((square_kind,diamond_kind,calligraphy_kind),('polygon','polygon','polygon'))
        self.assertNotEqual(square,angled)
        self.assertNotEqual(diamond,calligraphy)

    def test_calligraphic_stroke_is_independent_of_pointer_event_density(self):
        def draw(segmented):
            document = Document(Image.new('RGBA', (100, 72), (0, 0, 0, 0)))
            base = document.layer.pixels
            document.layer.pixels = base.copy()
            state = {'base': base, 'coverage': {}, 'tile_size': 32,
                     'spacing_residual': 0.0, 'dab_count': 0, 'dab_work': 0}
            start=(14.0, 13.0);end=(86.0, 57.0)
            points=[start]
            if segmented:
                points.extend((start[0]+(end[0]-start[0])*i/72,
                               start[1]+(end[1]-start[1])*i/72) for i in range(1,73))
            else:
                points.append(end)
            previous=None
            for point in points:
                document.paint(point, 24, previous=previous, erase=False, opacity=100,
                    hardness=100, color='#000000', inplace=True, stroke_state=state,
                    tip='Calligrafica')
                previous=point
            return np.asarray(document.layer.pixels)

        one_segment=draw(False)
        many_segments=draw(True)
        self.assertLessEqual(int(np.abs(one_segment.astype(np.int16)-many_segments.astype(np.int16)).max()),1)

    def test_hard_brush_keeps_a_subpixel_antialiased_edge(self):
        document = Document(Image.new('RGBA', (40, 40), (0, 0, 0, 0)))
        document.paint((20, 20), 8, erase=False, opacity=100, hardness=100,
                       color='#ffffff')

        alpha = np.asarray(document.layer.pixels.getchannel('A'))
        self.assertTrue(np.any((alpha > 0) & (alpha < 255)))

    def test_brush_respects_partial_and_empty_selection_pixels(self):
        document=Document(Image.new('RGBA',(32,32),(0,0,0,0)))
        selection=Image.new('L',(32,32),0);selection.putpixel((16,16),127)
        document.selection=selection
        document.paint((16,16),8,erase=False,opacity=100,hardness=100,color='#ffffff')
        self.assertIn(document.layer.pixels.getpixel((16,16))[3],range(120,135))
        self.assertEqual(document.layer.pixels.getpixel((16,15))[3],0)
        self.assertEqual(document.layer.pixels.getpixel((16,24))[3],0)

    def test_quick_brush_presets_are_valid_and_include_existing_settings(self):
        self.assertEqual(len(QUICK_BRUSH_PRESETS), 7)
        for config in QUICK_BRUSH_PRESETS.values():
            validated = validate_brush(config)
            self.assertIn(validated['tip'], ('Rotonda', 'Quadrata', 'Diamante', 'Calligrafica', 'RGBA-GRASS'))
            self.assertIn(validated['size'], range(1, 151))

    def test_quick_brush_presets_have_visible_distinct_previews(self):
        previews=[render_brush_preview(config,(108,38)) for config in QUICK_BRUSH_PRESETS.values()]
        self.assertTrue(all(preview.mode=='RGBA' and preview.size==(108,38) for preview in previews))
        self.assertTrue(all(np.unique(np.asarray(preview).reshape(-1,4),axis=0).shape[0]>2
                            for preview in previews))
        self.assertNotEqual(previews[0].tobytes(),previews[1].tobytes())

    def test_zero_hardness_keeps_a_visible_edge_gradient(self):
        pixels = self._draw(True)
        alpha = pixels[:, :, 3]
        edge_profile = [int(alpha[32 - offset, 50]) for offset in range(0, 11)]
        self.assertGreater(edge_profile[1], edge_profile[3])
        self.assertGreater(edge_profile[3], edge_profile[6])
        self.assertGreaterEqual(edge_profile[10], 0)
        self.assertLess(edge_profile[10], 16)

    def test_square_tip_fills_corners_that_round_tip_leaves_empty(self):
        round_doc = Document(Image.new('RGBA', (48, 48), (0, 0, 0, 0)))
        square_doc = Document(Image.new('RGBA', (48, 48), (0, 0, 0, 0)))
        round_doc.paint((24, 24), 10, erase=False, hardness=100, color='#ff0000', tip='Rotonda')
        square_doc.paint((24, 24), 10, erase=False, hardness=100, color='#ff0000', tip='Quadrata')
        self.assertEqual(round_doc.layer.pixels.getpixel((14, 14))[3], 0)
        self.assertGreater(square_doc.layer.pixels.getpixel((14, 14))[3], 0)
        self.assertLess(square_doc.layer.pixels.getpixel((14, 14))[3], 255)

    def test_diagonal_square_stroke_bounds_include_rotated_tip_corners(self):
        document=Document(Image.new('RGBA',(72,72),(0,0,0,0)))
        document.paint((50,50),10,previous=(20,20),erase=False,hardness=100,
                       color='#ff0000',tip='Quadrata')
        # A square nib swept along a diagonal extends farther on the canvas
        # axes than its radius; the prior radius-only dirty box clipped this.
        self.assertGreater(document.layer.pixels.getpixel((7,20))[3],0)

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

    def test_low_flow_is_independent_of_mouse_event_density(self):
        def draw(segmented):
            document=Document(Image.new('RGBA',(100,64),(0,0,0,0)))
            base=document.layer.pixels;document.layer.pixels=base.copy()
            state={'base':base,'coverage':{},'tile_size':32,'spacing_residual':0.0,
                   'dab_count':0,'dab_work':0}
            kwargs=dict(erase=False,opacity=70,hardness=0,color='#ff0000',inplace=True,
                        stroke_state=state,spacing=0,flow=18)
            document.paint((20,32),10,**kwargs)
            if segmented:
                previous=(20,32)
                for x in range(21,81):
                    document.paint((x,32),10,previous=previous,**kwargs)
                    previous=(x,32)
            else:
                document.paint((80,32),10,previous=(20,32),**kwargs)
            return np.asarray(document.layer.pixels)

        single=draw(False);many=draw(True)
        # Per-dab integer alpha rounding may differ by two values at most;
        # the previous event-based path differed by over 120 values.
        self.assertLessEqual(int(np.abs(single.astype(np.int16)-many.astype(np.int16)).max()),2)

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
