import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from editor import Document
from segment_brush import ribbon,paint,store_part,ROPE
from brush_presets import BrushPresetStore

class SegmentTests(unittest.TestCase):
    def test_caps_and_direction(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict('os.environ',AUTOMAZIONEHC_DATA_DIR=folder):
            ids=[store_part(Image.new('RGBA',(12,12),color)) for color in ('red','green','blue')]
            for mode in ('Ripeti','Allunga'):
                config=dict(ids=ids,mode=mode,reverse=False)
                store=BrushPresetStore(Path(folder)/'preset.json')
                store.save(mode,dict(segments=config))
                self.assertEqual(store.load()[mode]['segments'],config)
                for reverse in [False,True]:
                    config['reverse']=reverse
                    (x,y),img=ribbon([(5,20),(200,20)],config,12,(220,40))
                    pixels=[img.getpixel((i-x,20-y)) for i in range(6,200)]
                    self.assertTrue(all(c[3]==255 for c in pixels))
                    self.assertEqual(pixels[3][2 if reverse else 0],255)
                    self.assertEqual(pixels[-4][0 if reverse else 2],255)
                    self.assertEqual(pixels[90][1],128)
                self.assertIsNotNone(ribbon([(3,4),(5,4)],config,50,(50,50)))
    def test_curve_undo_and_mask(self):
        doc=Document(Image.new('RGBA',(200,100)))
        doc.selection=Image.new('L',doc.size)
        doc.selection.paste(128,(0,0,120,100))
        paint(doc,[(10,30),(80,70),(180,20)],dict(ids=ROPE,mode='Ripeti',reverse=False),30,100)
        self.assertEqual(doc.layer.pixels.getchannel('A').getextrema(),(0,128))
        self.assertLessEqual(doc.layer.pixels.getbbox()[2],120)
        doc.undo()
        self.assertIsNone(doc.layer.pixels.getbbox())

    def test_hairpin_has_no_clear_wedge(self):
        for reverse in [False,True]:
            (x,y),patch=ribbon([(160,-40),(398,45),(0,112)],
                dict(ids=ROPE,mode='Ripeti',reverse=reverse),64,(540,190))
            alpha=patch.getchannel('A')
            for col in range(330,370):
                for row in range(20,65):
                    self.assertGreater(alpha.getpixel((col-x,row-y)),240)

    def test_crossing_keeps_last_pass_and_its_transparency(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict('os.environ',AUTOMAZIONEHC_DATA_DIR=folder):
            for alpha in (255,128,0):
                red=store_part(Image.new('RGBA',(30,30),(255,0,0,255)))
                cap=Image.new('RGBA',(30,30),(0,0,255,alpha))
                cap.putpixel((0,0),(0,0,255,255))
                blue=store_part(cap)
                for reverse in (False,True):
                    ids=[blue,red,red] if reverse else [red,red,blue]
                    parts=dict(ids=ids,mode='Ripeti',reverse=reverse)
                    points=[(70,0),(70,140),(160,140),(160,70),(55,70)]
                    (x,y),img=ribbon(points,parts,30,(200,180))
                    for row in range(60,81):
                        self.assertEqual(img.getpixel((70-x,row-y)),(255-alpha,0,alpha,255))

    def test_separate_strokes(self):
        doc=Document(Image.new('RGBA',(180,180)))
        config=dict(ids=ROPE,mode='Ripeti',reverse=False)
        paint(doc,[(90,5),(90,175)],config,40,100)
        before=doc.layer.pixels.tobytes()
        paint(doc,[(5,90),(175,90)],config,40,100)
        (x,y),top=ribbon([(5,90),(175,90)],config,40,doc.size)
        self.assertEqual(doc.layer.pixels.crop((80,80,100,100)).tobytes(),
                         top.crop((80-x,80-y,100-x,100-y)).tobytes())
        doc.undo()
        self.assertEqual(doc.layer.pixels.tobytes(),before)
