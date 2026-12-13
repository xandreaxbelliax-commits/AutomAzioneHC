import unittest
from PIL import Image
from editor import Document
from fill_gradient import MODES,render,stops


class FillGradientTests(unittest.TestCase):
    def setUp(self):
        self.g=dict(mode='Lineare',colors=stops(['#ff0000','#00ff00','#0000ff']),
                    alpha=[[0,100],[100,100]],angle=0)
        self.doc=Document(Image.new('RGBA',(51,51)))

    def test_selection_and_undo(self):
        self.doc.selection=Image.new('L',(51,51))
        self.doc.selection.paste(128,(5,10,46,20))
        self.doc.fill(gradient=self.g)
        pixels=self.doc.layer.pixels
        self.assertEqual(pixels.getpixel((25,15)),(0,255,0,128))
        self.assertEqual(pixels.getpixel((46,15))[3],0)
        self.doc.undo()
        self.assertIsNone(self.doc.layer.pixels.getbbox())

    def test_diagonal_and_transparency(self):
        self.g['alpha']=[[0,100],[100,0]]
        self.doc.fill(point=(5,5),end=(45,45),gradient=self.g)
        pixels=self.doc.layer.pixels
        self.assertEqual(pixels.getpixel((5,5)),(255,0,0,255))
        self.assertEqual(pixels.getpixel((45,45))[3],0)
        self.assertEqual(pixels.getpixel((5,45)),pixels.getpixel((45,5)))

    def test_radius(self):
        for mode in MODES:
            self.g['mode']=mode
            im=render((51,51),(0,0,51,51),self.g,(25,25),(45,25))
            if mode=='Circolare':
                self.assertEqual(im.getpixel((25,35)),(0,255,0,255))
                self.assertEqual(im.getpixel((5,25)),(0,0,255,255))

    def test_lock(self):
        self.doc.layer.lock_alpha=True
        self.assertEqual(self.doc.fill(gradient=self.g),0)
