import unittest
from PIL import Image

from app import Studio
from editor import Document,Layer


class Value:
    def __init__(self,value):self.value=value
    def get(self):return self.value


class LayerMovePreviewTests(unittest.TestCase):
    def test_translating_a_selected_group_reuses_its_composite(self):
        document_size=(100,80);layer_size=(40,40)
        lower=Layer('Lower',Image.new('RGBA',layer_size,(220,20,10,255)),identity='lower')
        upper=Layer('Upper',Image.new('RGBA',layer_size,(10,40,220,128)),identity='upper')
        document=Document(Image.new('RGBA',document_size));document.layers=[lower,upper];document.active=1
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(True)
        studio.selected_layer_ids={'lower','upper'}
        studio.moving_viewport_cache=None;studio.moving_viewport_group_cache=None
        box=(20,10,60,50);shown_size=(60,60)

        before=Studio.composite_moving_layer_display(studio,box,shown_size,1.5)
        cached_group=studio.moving_viewport_group_cache[3]
        lower.x+=5;upper.x+=5
        after=Studio.composite_moving_layer_display(studio,box,shown_size,1.5)

        self.assertIs(studio.moving_viewport_group_cache[3],cached_group)
        self.assertNotEqual(before.tobytes(),after.tobytes())

    def test_zoomed_preview_crops_large_moving_layers_to_the_viewport(self):
        size=(100,80)
        lower=Layer('Lower',Image.new('RGBA',size,(220,20,10,255)),identity='lower',opacity=72)
        upper=Layer('Upper',Image.new('RGBA',size,(10,40,220,128)),identity='upper',opacity=83)
        document=Document(Image.new('RGBA',size));document.layers=[lower,upper];document.active=1
        studio=Studio.__new__(Studio);studio.doc=document;studio.only_selected=Value(True)
        studio.selected_layer_ids={'lower','upper'}
        studio.moving_viewport_cache=None;studio.moving_viewport_group_cache=None
        box=(20,10,60,50);shown_size=(60,60)

        preview=Studio.composite_moving_layer_display(studio,box,shown_size,1.5)

        expected=Image.new('RGBA',shown_size)
        for layer in (lower,upper):
            expected.alpha_composite(document.display_pixels(layer).crop(box).resize(shown_size,Image.Resampling.NEAREST))
        self.assertEqual(preview.size,shown_size)
        self.assertEqual(preview.tobytes(),expected.tobytes())

        lower.x=50
        moved=Studio.composite_moving_layer_display(studio,box,shown_size,1.5)
        expected=Image.new('RGBA',shown_size)
        for layer in (lower,upper):
            left=max(box[0],layer.x);right=min(box[2],layer.x+layer.pixels.width)
            if right<=left:continue
            source=document.display_pixels(layer).crop((left-layer.x,box[1],right-layer.x,box[3]))
            x0=round((left-box[0])*shown_size[0]/(box[2]-box[0]))
            x1=round((right-box[0])*shown_size[0]/(box[2]-box[0]))
            expected.alpha_composite(source.resize((x1-x0,shown_size[1]),Image.Resampling.NEAREST),(x0,0))
        self.assertEqual(moved.tobytes(),expected.tobytes())


if __name__=='__main__':
    unittest.main()
