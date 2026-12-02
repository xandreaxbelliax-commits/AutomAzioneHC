import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw

from app import Studio
from editor import Document, Layer, cache_layer_alpha_info


class Value:
    def __init__(self,value):self.value=value
    def get(self):return self.value


class CropContentBoundsTests(unittest.TestCase):
    def test_crop_bounds_reuse_cached_alpha_bounds_for_visible_layers(self):
        document=Document(Image.new('RGBA',(24,20)))
        first=Layer('First',Image.new('RGBA',(10,8)),x=4,y=5)
        ImageDraw.Draw(first.pixels).rectangle((2,1,6,4),fill=(20,40,60,255))
        hidden=Layer('Hidden',Image.new('RGBA',(8,8),(1,2,3,255)),x=1,y=2,visible=False)
        transparent=Layer('Transparent',Image.new('RGBA',(6,6)),x=3,y=4)
        zero_opacity=Layer('Zero opacity',Image.new('RGBA',(7,7),(1,2,3,255)),opacity=0)
        document.layers=[first,hidden,transparent,zero_opacity]
        for layer in document.layers:cache_layer_alpha_info(layer)
        studio=Studio.__new__(Studio)
        studio.doc=document;studio.crop_bounds_cache=None
        studio.preview_ai=Value(False);studio.params=lambda:()
        studio.ai_mask=None;studio.ai_layer=None

        with patch.object(Image.Image,'getchannel',side_effect=AssertionError('alpha bounds should be cached')):
            bounds=Studio.crop_content_bounds(studio)

        self.assertEqual(bounds,[(6,6,11,10)])

    def test_crop_bounds_match_layer_alpha_after_pixels_change(self):
        document=Document(Image.new('RGBA',(24,20)))
        layer=Layer('Changed',Image.new('RGBA',(8,7)),x=3,y=4)
        document.layers=[layer]
        studio=Studio.__new__(Studio)
        studio.doc=document;studio.crop_bounds_cache=None
        studio.preview_ai=Value(False);studio.params=lambda:()
        studio.ai_mask=None;studio.ai_layer=None

        self.assertEqual(Studio.crop_content_bounds(studio),[])
        changed=Image.new('RGBA',(8,7))
        ImageDraw.Draw(changed).rectangle((1,2,5,5),fill=(90,80,70,255))
        layer.pixels=changed;document.composition_revision+=1
        studio.crop_bounds_cache=None

        self.assertEqual(Studio.crop_content_bounds(studio),[(4,6,9,10)])


if __name__=='__main__':
    unittest.main()
