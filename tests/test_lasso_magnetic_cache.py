import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import Studio


class MagneticLassoCacheTests(unittest.TestCase):
    def make_studio(self):
        layer = SimpleNamespace(identity='layer-1', pixels=object(), x=4, y=7)
        studio = Studio.__new__(Studio)
        studio.doc = SimpleNamespace(revision=3, layer=layer)
        studio.tool = SimpleNamespace(get=lambda: 'Laccio poligonale')
        studio.lasso_angle_active = lambda: False
        studio.lasso_key_shift = True
        studio.scale = 1.0
        studio.lasso_magnet_radius = SimpleNamespace(get=lambda: 12)
        studio.lasso_magnet_color = SimpleNamespace(get=lambda: 12)
        studio.lasso_magnet_opacity = SimpleNamespace(get=lambda: 5)
        studio.lasso_magnet_use_color = SimpleNamespace(get=lambda: True)
        studio.lasso_magnet_use_opacity = SimpleNamespace(get=lambda: True)
        studio.status = SimpleNamespace(set=lambda message: None)
        studio.lasso_magnet_trace_cache = None
        studio.lasso_magnet_target = None
        return studio, layer

    def test_reuses_identical_magnetic_trace_for_preview_after_adding_point(self):
        studio, _ = self.make_studio()
        point = (30.0, 40.0)
        with patch('app.magnetic_trace', return_value=([point], True)) as trace:
            added = studio.lasso_trace_points(point, state=1, return_hit=True)
            preview = studio.lasso_trace_points(point, state=1)

        self.assertEqual(trace.call_count, 1)
        self.assertEqual(added, ([point], True))
        self.assertEqual(preview, [point])
        self.assertEqual(studio.lasso_magnet_target, point)

    def test_recomputes_when_trace_inputs_change(self):
        studio, layer = self.make_studio()
        point = (30.0, 40.0)
        radius = {'value': 12}
        studio.lasso_magnet_radius.get = lambda: radius['value']
        with patch('app.magnetic_trace', return_value=([point], True)) as trace:
            studio.lasso_trace_points(point, state=1, return_hit=True)
            radius['value'] = 13
            studio.lasso_trace_points(point, state=1, return_hit=True)
            studio.doc.revision += 1
            studio.lasso_trace_points(point, state=1, return_hit=True)
            layer.pixels = object()
            studio.lasso_trace_points(point, state=1, return_hit=True)

        self.assertEqual(trace.call_count, 4)


if __name__ == '__main__':
    unittest.main()
