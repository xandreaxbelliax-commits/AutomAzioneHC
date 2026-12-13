import os
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
import brush_library as library
from brush_presets import render_brush_preview
from editor import Document


class BrushLibraryTests(unittest.TestCase):
    def test_collection(self):
        self.assertEqual(len(library.PRESETS),30)
        for name,c in library.PRESETS.items():
            with self.subTest(name=name):
                preview=render_brush_preview(c)
                self.assertGreater(len(preview.getcolors(100000)),1)
                doc=Document(Image.new('RGBA',(320,160)))
                doc.paint((250,80),c['size']/2,False,(50,80),tip=c['tip'],
                          spacing=c['spacing'],flow=c['flow'],hardness=c['hardness'])
                self.assertIsNotNone(doc.layer.pixels.getbbox())
                if name=='Confetti':
                    self.assertGreater(len({p[:3] for p in doc.layer.pixels.getdata() if p[3]}),1)

    def test_sample(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,AUTOMAZIONEHC_DATA_DIR=folder):
            tip=library.save_tip(Image.new('RGBA',(50,20),'black'))
            doc=Document(Image.new('RGBA',(100,100)))
            doc.paint((50,50),25,False,tip=tip)
            l,t,r,b=doc.layer.pixels.getbbox()
            self.assertGreater(r-l,b-t)

    def test_rgba_stamp_keeps_transparent_edges_without_a_sampling_mask(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,AUTOMAZIONEHC_DATA_DIR=folder):
            tip=library.save_image_tip(Image.new('RGBA',(8,8),(20,40,60,255)))
            dx=np.asarray(((-4.1,-4.0,-3.9,3.9,4.0,4.1),),dtype=np.float32)
            dy=np.zeros_like(dx)
            sampled=library.imprint_rgba(tip,dx,dy,4)
            self.assertEqual(sampled[0,:,3].tolist(),[0,255,255,255,0,0])
            self.assertEqual(sampled[0,1,:3].tolist(),[20,40,60])

    def test_realistic_rgba_tip_paints_over_an_opaque_layer(self):
        import numpy as np
        doc=Document(Image.new('RGBA',(320,120),(30,45,60,255)))
        base=doc.layer.pixels.copy()
        state={'base':base,'coverage':{},'tile_size':32,'spacing_residual':0.0,
               'dab_count':0,'dab_work':0}
        doc.paint((160,60),56,False,opacity=65,previous=None,tip='RGBA-GRASS',spacing=42,
                  flow=100,stroke_state=state,inplace=True)
        pixels=np.asarray(doc.layer.pixels)
        self.assertTrue(np.all(pixels[:,:,3]==255))
        self.assertGreater(np.unique(pixels[:,:,:3].reshape(-1,3),axis=0).shape[0],1)
        self.assertGreater(np.count_nonzero(np.any(pixels[:,:,:3]!=(30,45,60),axis=2)),0)

    def test_grass_palette(self):
        from brush_presets import BrushPresetStore
        import numpy as np
        colors=['#447711','#99cc33','#112200']
        config=dict(library.PRESETS['Grass'],multicolor=True,colors=colors)
        with tempfile.TemporaryDirectory() as folder:
            from pathlib import Path
            store=BrushPresetStore(Path(folder)/'preset.json')
            store.save('Erba',config)
            saved=store.load()['Erba']
            self.assertEqual(saved['colors'],colors)
            self.assertTrue(saved['multicolor'])
            render_brush_preview(saved)
        doc=Document(Image.new('RGBA',(600,96)))
        state=dict(base=doc.layer.pixels.copy(),coverage={},tile_size=32,palette_rng=np.random.default_rng(42))
        for x in range(40,560,10):
            doc.paint((x,48),35,False,(x-10,48),tip='Grass',palette=colors,
                      spacing=25,stroke_state=state,inplace=True)
        actual={rgb[:3] for count,rgb in doc.layer.pixels.getcolors(10000) if rgb[3]}
        self.assertTrue({tuple(bytes.fromhex(c[1:])) for c in colors} <= actual)
        self.assertGreater(len(actual),3)
        self.assertTrue(all(17<=r<=153 and 34<=g<=204 and 0<=b<=51 for r,g,b in actual))

    def test_weighted_palette(self):
        from brush_presets import validate_brush
        colors=['#447711','#99cc33','#112200']
        with self.assertRaises(ValueError):
            validate_brush(dict(colors=colors,weights=[60,30,11]))
        doc=Document(Image.new('RGBA',(300,96)))
        doc.paint((250,48),35,False,(40,48),tip='Grass',palette=colors,
                  weights=[0,100,0],spacing=25)
        actual={rgb[:3] for count,rgb in doc.layer.pixels.getcolors(10000) if rgb[3]}
        self.assertEqual(actual,{(153,204,51)})

    def test_gradient_tip_and_preset(self):
        from brush_presets import BrushPresetStore
        from pathlib import Path
        gradient=dict(mode='Lineare',angle=0,colors=[[0,'#ff0000'],[50,'#00ff00'],[100,'#0000ff']],
                      alpha=[[0,100],[100,50]])
        with tempfile.TemporaryDirectory() as folder:
            store=BrushPresetStore(Path(folder)/'preset.json')
            store.save('mix',dict(gradient=gradient,tip='Quadrata'))
            saved=store.load()['mix']
            self.assertEqual(saved['gradient'],gradient)
            render_brush_preview(saved)
        doc=Document(Image.new('RGBA',(100,100)))
        doc.paint((50,50),25,False,tip='Quadrata',tip_gradient=gradient)
        left,mid,right=[doc.layer.pixels.getpixel((x,50)) for x in (29,50,71)]
        self.assertGreater(left[0],200)
        self.assertGreater(mid[1],230)
        self.assertGreater(right[2],200)
        self.assertGreater(left[3],right[3])

    def test_overlap_with_gradient_weights(self):
        from brush_presets import validate_brush
        def gradient(color):
            return dict(mode='Lineare',angle=0,colors=[[0,color],[100,color]],alpha=[[0,50],[100,50]])
        palette=[gradient('#ff0000'),gradient('#0000ff'),'#00ff00']
        config=validate_brush(dict(colors=palette,weights=[50,50,0],multicolor=True,feather=15))
        render_brush_preview(config)
        doc=Document(Image.new('RGBA',(80,80)))
        state=dict(base=doc.layer.pixels.copy(),coverage={},tile_size=32)
        for weights in ([100,0,0],[0,100,0]):
            doc.paint((40,40),20,False,tip='Quadrata',palette=palette,weights=weights,
                      stroke_state=state,inplace=True,feather=30)
        r,g,b,a=doc.layer.pixels.getpixel((40,40))
        self.assertEqual(g,0)
        self.assertAlmostEqual(r,85,delta=2)
        self.assertAlmostEqual(b,170,delta=2)
        self.assertAlmostEqual(a,192,delta=2)
        self.assertTrue(0<doc.layer.pixels.getpixel((61,40))[3]<a)
