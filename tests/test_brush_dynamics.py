import unittest
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from editor import Document
from brush_presets import BrushPresetStore,validate_brush
from brush_dynamics import DEFAULT,smooth
from segment_brush import ROPE


class DynamicsTests(unittest.TestCase):
    def test_roundtrip(self):
        old=dict(segments=dict(ids=ROPE,mode='Ripeti',reverse=False))
        self.assertTrue(validate_brush(old)['composite'])
        config=dict(old,composite=False,curve=78,dynamics=dict(DEFAULT,count=6,scatter=85))
        with tempfile.TemporaryDirectory() as folder:
            store=BrushPresetStore(Path(folder)/'preset.json')
            store.save('mixed',config)
            self.assertEqual(store.load()['mixed'],validate_brush(config))

    def test_scatter(self):
        doc=Document(Image.new('RGBA',(150,150)))
        state=dict(base=doc.layer.pixels.copy(),coverage={},tile_size=32,dynamics_rng=np.random.default_rng(42))
        doc.paint((75,75),8,False,options=dict(DEFAULT,count=12,scatter=200,both=1),stroke_state=state)
        self.assertEqual(state['dab_count'],12)
        x,y,r,b=doc.layer.pixels.getbbox()
        self.assertGreater(min(r-x,b-y),20)

    def test_tremor(self):
        p=(0,0)
        trace=[]
        for x in range(1,60):
            q=(x,(-1)**x*2)
            self.assertEqual(smooth(p,q,0),q)
            p=smooth(p,q,90)
            trace.append(p[1])
        self.assertLess(np.std(trace),1)

    def test_strong_stabilizer(self):
        from brush_lines import straighten
        points=[(0,0),(50,100),(100,0)]
        self.assertEqual(straighten(points,100),points)
        self.assertEqual(straighten(points,500)[1],(50,1))
        self.assertTrue(1<straighten(points,300)[1][1]<100)
        self.assertEqual(validate_brush(dict(stabilization=500))['stabilization'],500)
