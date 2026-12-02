import unittest
from unittest.mock import patch

from PIL import Image

from app import Studio
from editor import Document


class Value:
    def __init__(self,value):self.value=value
    def get(self):return self.value
    def set(self,value):self.value=value


class EyedropperSamplingTests(unittest.TestCase):
    def _studio(self,document,display_cache):
        studio=Studio.__new__(Studio)
        studio.doc=document;studio.cached_document=display_cache
        studio.cached_revision=(id(document),document.composition_revision)
        studio.only_selected=Value(False);studio.preview_ai=Value(False)
        studio.adjustment_preview=None;studio.free_transform_state=None
        studio.move_preview_active=False;studio.puppet=None
        studio.color_picker=None;studio.color_picker_target=None;studio.color_picker_baseline=None
        studio.active_color_target=Value('foreground');studio.point=lambda _event:(1,1)
        studio.color_picker_baseline=None
        studio.draw_color_swatches=lambda:None
        studio.status=Value('');studio.sampled=[]
        studio.set_color=lambda color,target:studio.sampled.append((color,target))
        return studio

    def test_fresh_document_display_cache_supplies_sample_without_recomposing(self):
        document=Document(Image.new('RGBA',(8,8),(20,80,140,255)))
        display=document.composite_for_display()
        studio=self._studio(document,display)

        with patch.object(document,'composite',side_effect=AssertionError('fresh display cache should be sampled')):
            Studio.sample_canvas_color(studio,None)

        self.assertEqual(studio.sampled,[('#14508c','foreground')])

    def test_stale_display_cache_falls_back_to_current_document_composite(self):
        document=Document(Image.new('RGBA',(8,8),(20,80,140,255)))
        display=document.composite_for_display()
        document.layer.pixels=Image.new('RGBA',(8,8),(200,30,10,255));document.changed()
        studio=self._studio(document,display)
        studio.cached_revision=(id(document),document.composition_revision-1)

        Studio.sample_canvas_color(studio,None)

        self.assertEqual(studio.sampled,[('#c81e0a','foreground')])

    def test_selected_layer_view_does_not_sample_filtered_display_cache(self):
        document=Document(Image.new('RGBA',(8,8),(20,80,140,255)))
        display=Image.new('RGBA',(8,8),(200,30,10,255))
        studio=self._studio(document,display);studio.only_selected.set(True)

        Studio.sample_canvas_color(studio,None)

        self.assertEqual(studio.sampled,[('#14508c','foreground')])


if __name__=='__main__':
    unittest.main()
