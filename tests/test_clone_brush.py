import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from advanced_editing import AdvancedEditingUI, clone_dab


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
        studio.preview_ai=Value(True);studio.schedule=lambda:None

        with patch('advanced_editing.clone_dab',side_effect=lambda target,*args,**kwargs:target):
            AdvancedEditingUI.clone_to(studio,(8,8))

        self.assertIsNone(layer._alpha_info_cache)


if __name__ == '__main__':
    unittest.main()
