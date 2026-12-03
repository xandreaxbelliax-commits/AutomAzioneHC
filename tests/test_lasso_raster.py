import unittest
import math
import random
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image

from lasso_raster import rasterize_polygon, warm_polygon_rasterizer
import editor
from app import Studio


class LassoRasterTests(unittest.TestCase):
    def test_non_antialiased_cropped_path_allocates_only_the_local_bounds(self):
        size=(6000,4000)
        points=((2200.25,1700.5),(2500.75,1700.5),(2500.75,1950.25),(2200.25,1950.25))
        expected_full=editor.polygon_selection(size,points,antialias=False)
        expected_bounds=editor.polygon_bounds(size,points)
        original_new=editor.Image.new
        allocations=[]
        def tracked_new(mode,requested_size,color=0):
            allocations.append(requested_size)
            return original_new(mode,requested_size,color)

        with patch.object(editor.Image,'new',side_effect=tracked_new):
            actual,bounds=editor.polygon_selection(size,points,antialias=False,return_bounds=True,cropped=True)

        self.assertEqual(bounds,expected_bounds)
        self.assertEqual(actual.size,(bounds[2]-bounds[0],bounds[3]-bounds[1]))
        self.assertEqual(len(allocations),1)
        self.assertLess(allocations[0][0]*allocations[0][1],size[0]*size[1]//100)
        self.assertEqual(actual.tobytes(),expected_full.crop(bounds).tobytes())

    def test_non_antialiased_crops_match_full_raster_for_irregular_off_canvas_polygons(self):
        size=(128,96);rng=random.Random(374)
        for case in range(60):
            points=tuple((rng.uniform(-35,160),rng.uniform(-30,125)) for _ in range(rng.randint(3,12)))
            bounds=editor.polygon_bounds(size,points)
            if bounds is None:continue
            with self.subTest(case=case):
                full=editor.polygon_selection(size,points,antialias=False)
                local,actual_bounds=editor.polygon_selection(size,points,antialias=False,cropped=True,return_bounds=True)
                self.assertEqual(actual_bounds,bounds)
                self.assertEqual(local.tobytes(),full.crop(bounds).tobytes())

    def test_lasso_add_without_antialias_uses_local_merge(self):
        document=SimpleNamespace(
            size=(100,100),selection=Image.new('L',(100,100),0),revision=4,
            history=[object()],checkpoint_selection=lambda:None,
            changed=lambda **kwargs:None,
        )
        studio=Studio.__new__(Studio)
        studio.doc=document;studio.busy=False;studio.lasso_points=[(20,20),(40,20),(40,40),(20,40)]
        studio.lasso_mode='add';studio.lasso_strength=SimpleNamespace(get=lambda:100)
        studio.selection_feather=SimpleNamespace(get=lambda:0);studio.selection_feather_lasso=SimpleNamespace(get=lambda:False)
        studio.selection_antialias=SimpleNamespace(get=lambda:False);studio.lasso_history=[]
        studio.lasso_start_state=None;studio.closed_lasso_stack=[];studio.auto_selection=False
        studio.render=lambda:None;studio.status=SimpleNamespace(set=lambda message:None)
        bounds=(19,19,42,42);local_polygon=Image.new('L',(23,23),255)

        with patch('app.polygon_selection',return_value=(local_polygon,bounds)) as rasterize, \
             patch('app.combine_selection_region',return_value=document.selection.copy()) as local_merge, \
             patch('app.combine_selection',return_value=document.selection.copy()) as full_merge:
            Studio.close_lasso(studio)

        self.assertTrue(rasterize.call_args.kwargs['cropped'])
        self.assertEqual(rasterize.call_args.kwargs['precomputed_bounds'],bounds)
        local_merge.assert_called_once()
        full_merge.assert_not_called()

    def test_numba_path_matches_existing_8x8_coverage(self):
        warm_polygon_rasterizer()
        polygons = [
            ((2.0, 2.0), (17.0, 2.0), (17.0, 13.0), (2.0, 13.0)),
            ((1.25, 1.7), (18.4, 4.1), (14.8, 17.2), (5.3, 15.6)),
            ((-2.3, 3.4), (11.2, -1.5), (21.8, 9.7), (9.4, 19.6), (-3.0, 13.2)),
            ((2.0, 2.0), (18.0, 17.0), (2.0, 17.0), (18.0, 2.0)),
            tuple((10 + 8 * math.cos(i * 0.31),
                   10 + 7 * math.sin(i * 0.31)) for i in range(21)),
        ]
        original_function = editor._polygon_rasterizer
        original_state = editor._polygon_rasterizer_state
        try:
            editor._polygon_rasterizer = None
            editor._polygon_rasterizer_state = 'failed'
            for points in polygons:
                for cropped in (False, True):
                    with self.subTest(points=points, cropped=cropped):
                        expected, expected_bounds = editor.polygon_selection(
                            (20, 20), points, return_bounds=True, cropped=cropped,
                        )
                        editor._polygon_rasterizer = rasterize_polygon
                        editor._polygon_rasterizer_state = 'ready'
                        actual, actual_bounds = editor.polygon_selection(
                            (20, 20), points, return_bounds=True, cropped=cropped,
                        )
                        self.assertEqual(actual_bounds, expected_bounds)
                        self.assertEqual(actual.tobytes(), expected.tobytes())
                        editor._polygon_rasterizer = None
                        editor._polygon_rasterizer_state = 'failed'
        finally:
            editor._polygon_rasterizer = original_function
            editor._polygon_rasterizer_state = original_state


if __name__ == '__main__':
    unittest.main()
