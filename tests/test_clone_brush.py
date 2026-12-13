import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from advanced_editing import AdvancedEditingUI, clone_dab, clone_overlay_patch


class CloneBrushTests(unittest.TestCase):
    def test_square_clone_tip_samples_corner_outside_round_tip(self):
        source = Image.new('RGBA', (48, 48), (255, 0, 0, 255))
        target = Image.new('RGBA', (48, 48), (0, 0, 0, 0))
        round_result = clone_dab(target, source, (24, 24), (24, 24), 10, 100, 100, tip='Rotonda')
        square_result = clone_dab(target, source, (24, 24), (24, 24), 10, 100, 100, tip='Quadrata')
        self.assertEqual(round_result.getpixel((15, 15))[3], 0)
        self.assertEqual(square_result.getpixel((15, 15)), (255, 0, 0, 255))

    def test_clone_flow_controls_per_dab_opacity(self):
        source=Image.new('RGBA',(32,32),(255,0,0,255))
        target=Image.new('RGBA',(32,32),(0,0,0,0))
        result=clone_dab(target,source,(16,16),(16,16),8,100,100,flow=25)
        self.assertEqual(result.getpixel((16,16)),(255,0,0,64))

    def test_diamond_clone_tip_leaves_diagonal_corner_empty(self):
        source=Image.new('RGBA',(48,48),(255,0,0,255))
        target=Image.new('RGBA',(48,48),(0,0,0,0))
        diamond=clone_dab(target,source,(24,24),(24,24),10,100,100,tip='Diamante')
        self.assertEqual(diamond.getpixel((31,29))[3],0)

    def test_calligraphic_clone_tip_has_antialiased_narrow_edge(self):
        target=Image.new('RGBA',(41,41),(0,0,0,0))
        source=Image.new('RGBA',(41,41),(255,255,255,255))
        result=clone_dab(target,source,(20,20),(20,20),10,100,100,tip='Calligrafica')
        self.assertEqual(result.getpixel((20,20))[3],255)
        self.assertGreater(result.getpixel((18,23))[3],0)
        self.assertLess(result.getpixel((18,23))[3],255)
        self.assertEqual(result.getpixel((27,20))[3],0)

    def test_clone_x_scale_changes_source_sampling_distance(self):
        source=Image.new('RGBA',(40,40))
        for x in range(source.width):
            for y in range(source.height):source.putpixel((x,y),(x*5,0,0,255))
        target=Image.new('RGBA',(40,40),(0,0,0,0))
        result=clone_dab(target,source,(20,20),(10,20),4,100,100,
                         scale_x=2.0,scale_y=1.0)
        self.assertEqual(result.getpixel((20,20)),(50,0,0,255))
        self.assertEqual(result.getpixel((21,20)),(60,0,0,255))

    def test_clone_flip_mirrors_sampled_pixels(self):
        source=Image.new('RGBA',(40,40))
        for x in range(source.width):
            for y in range(source.height):source.putpixel((x,y),(x*5,0,0,255))
        target=Image.new('RGBA',(40,40),(0,0,0,0))
        result=clone_dab(target,source,(20,20),(20,20),5,100,100,flip_horizontal=True)
        self.assertEqual(result.getpixel((21,20)),(95,0,0,255))

    def test_clone_rotation_changes_sampled_pixel_direction(self):
        source=Image.new('RGBA',(40,40))
        for x in range(source.width):
            for y in range(source.height):source.putpixel((x,y),(y*5,0,0,255))
        target=Image.new('RGBA',(40,40),(0,0,0,0))
        result=clone_dab(target,source,(20,20),(20,20),5,100,100,rotation=90)
        self.assertEqual(result.getpixel((20,20)),(100,0,0,255))
        self.assertEqual(result.getpixel((21,20)),(95,0,0,255))

    def test_clone_invert_preserves_full_opacity_and_inverts_rgb(self):
        source=Image.new('RGBA',(32,32),(10,20,30,255))
        target=Image.new('RGBA',(32,32),(0,0,0,0))
        result=clone_dab(target,source,(16,16),(16,16),6,100,100,invert=True)
        self.assertEqual(result.getpixel((16,16)),(245,235,225,255))

    def test_clone_multiply_blends_sample_colors_with_destination(self):
        source=Image.new('RGBA',(32,32),(128,128,128,255))
        target=Image.new('RGBA',(32,32),(128,128,128,255))
        result=clone_dab(target,source,(16,16),(16,16),6,100,100,mode='Moltiplica')
        self.assertEqual(result.getpixel((16,16)),(64,64,64,255))

    def test_clone_overlay_preview_respects_opacity(self):
        source=Image.new('RGBA',(24,24),(220,40,30,255))
        preview=clone_overlay_patch(source,(12,12),5,100,opacity=40)
        self.assertEqual(preview.getpixel((5,5)),(220,40,30,102))
        self.assertEqual(preview.getpixel((0,0))[3],0)

    def test_clone_respects_partial_and_empty_selection_pixels(self):
        target=Image.new('RGBA',(40,40),(0,0,0,0))
        source=Image.new('RGBA',(40,40),(220,40,70,255))
        selection=Image.new('L',(40,40),0);selection.putpixel((20,20),128)
        result=clone_dab(target,source,(20,20),(20,20),6,100,100,selection=selection)
        self.assertIn(result.getpixel((20,20))[3],range(120,135))
        self.assertEqual(result.getpixel((19,20))[3],0)

    def test_clone_sample_image_is_reused_and_invalidated_when_pixels_change(self):
        class Document:
            def __init__(self):
                self.size=(8,8);self.active=0;self.composition_revision=0;self.render_calls=0
                self.layers=[SimpleNamespace(identity='layer',pixels=Image.new('RGBA',(8,8)),
                                              x=0,y=0,visible=True,opacity=100)]
            @property
            def layer(self):return self.layers[self.active]
            def render_layer(self):
                self.render_calls+=1
                return self.layers[self.active].pixels.copy()

        class Value:
            def __init__(self,value):self.value=value
            def get(self):return self.value

        document=Document();studio=AdvancedEditingUI.__new__(AdvancedEditingUI)
        studio.doc=document;studio.clone_sample=Value('Livello attivo');studio.clone_sample_cache=None
        first=studio.clone_sample_image();second=studio.clone_sample_image()
        self.assertIs(first,second)
        self.assertEqual(document.render_calls,1)
        document.layers[0].pixels=Image.new('RGBA',(8,8),(10,20,30,255))
        third=studio.clone_sample_image()
        self.assertIsNot(first,third)
        self.assertEqual(document.render_calls,2)

    def test_following_dabs_can_update_the_first_copy_without_copying_full_layer(self):
        source=Image.new('RGBA',(96,64),(220,40,30,255))
        original=Image.new('RGBA',(96,64),(0,0,0,0))
        baseline=original
        baseline=clone_dab(baseline,source,(20,24),(20,24),8,100,100)
        baseline=clone_dab(baseline,source,(54,32),(54,32),8,100,100)

        working=original
        first=clone_dab(working,source,(20,24),(20,24),8,100,100)
        second=clone_dab(first,source,(54,32),(54,32),8,100,100,in_place=True)

        self.assertIsNot(first,original)
        self.assertIs(second,first)
        self.assertEqual(original.getpixel((20,24))[3],0)
        self.assertEqual(second.tobytes(),baseline.tobytes())

    def test_clone_stroke_invalidates_cached_layer_alpha_bounds(self):
        class Value:
            def __init__(self,value):self.value=value
            def get(self):return self.value
            def set(self,value):self.value=value

        pixels=Image.new('RGBA',(24,24),(0,0,0,0))
        layer=SimpleNamespace(identity='layer',pixels=pixels,x=0,y=0,_alpha_info_cache=('cached',))
        document=SimpleNamespace(layer=layer,selection=None,changed=lambda:None)
        studio=AdvancedEditingUI.__new__(AdvancedEditingUI)
        studio.doc=document;studio.clone_stroke={'doc':document,'identity':'layer','last':(8,8),
            'image':Image.new('RGBA',(24,24),(20,30,40,255)),'offset':(0,0),'dab_count':1,
            'spacing_residual':0.0,'spacing_degraded':False,'dab_work':0}
        studio.brush_spacing=Value(0);studio.brush=Value(4);studio.brush_opacity=Value(100)
        studio.brush_hardness=Value(100);studio.clone_mode=Value('Normale');studio.brush_tip=Value('Rotonda')
        studio.brush_flow=Value(100);studio.clone_rotation=Value(0)
        studio.clone_flip_horizontal=Value(False);studio.clone_flip_vertical=Value(False)
        studio.clone_offset_x=Value(0);studio.clone_offset_y=Value(0)
        studio.clone_scale_x=Value(100);studio.clone_scale_y=Value(100)
        studio.clone_clip_selection=Value(True);studio.clone_invert=Value(False)
        studio.preview_ai=Value(True);studio.schedule=lambda:None

        with patch('advanced_editing.clone_dab',side_effect=lambda target,*args,**kwargs:target):
            AdvancedEditingUI.clone_to(studio,(8,8))

        self.assertIsNone(layer._alpha_info_cache)


if __name__ == '__main__':
    unittest.main()
