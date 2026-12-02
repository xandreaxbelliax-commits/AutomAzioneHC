import unittest
import weakref
from types import MethodType, SimpleNamespace

from PIL import Image

from app import Studio, next_surviving_video_frame
from editor import Document, Layer, cache_layer_alpha_info


class CountingLayers(list):
    def __init__(self, values):
        super().__init__(values)
        self.iterations = 0

    def __iter__(self):
        self.iterations += 1
        return super().__iter__()


class FakeListbox:
    def __init__(self, selected=(), nearest_row=0):
        self.selected = set(selected)
        self.active = None
        self.anchor = None
        self.nearest_row = nearest_row

    def curselection(self):
        return tuple(sorted(self.selected))

    def selection_clear(self, first, last):
        if first == 0 and last == 'end':
            self.selected.clear()
            return
        self.selected.difference_update(range(int(first), int(last) + 1))

    def selection_set(self, first, last=None):
        if last is None:
            last = first
        self.selected.update(range(int(first), int(last) + 1))

    def activate(self, row):
        self.active = row

    def selection_anchor(self, row):
        self.anchor = row

    def index(self, target):
        if target == 'anchor':return 0 if self.anchor is None else self.anchor
        if target == 'active':return 0 if self.active is None else self.active
        return int(target)

    def nearest(self, y):
        return self.nearest_row

    def focus_set(self):
        pass

    def configure(self, **kwargs):
        pass


class FakeVar:
    def __init__(self, value=None):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class FakeTclVar:
    def __init__(self, name, values):
        self._name = name
        self.values = list(values)


class FakeTkCall:
    def __init__(self, variables):
        self.variables = variables

    def call(self, command, name, row, value):
        if command != 'lset':
            raise AssertionError(command)
        self.variables[name].values[int(row)] = value


class PixelProbe:
    def __init__(self, size=(10, 10)):
        self.width, self.height = size
        self.size = size
        self.pixel_reads = 0

    def getpixel(self, point):
        self.pixel_reads += 1
        raise AssertionError(f'unexpected pixel read at {point}')


class VideoLayerSelectionTests(unittest.TestCase):
    def make_studio(self, selected_layers=('video:3', 'video:5')):
        layers = CountingLayers([
            Layer('Frame 9', Image.new('RGBA', (4, 4)), identity='video:9'),
            Layer('Frame 5', Image.new('RGBA', (4, 4)), identity='video:5'),
            Layer('Frame 3', Image.new('RGBA', (4, 4)), identity='video:3'),
        ])
        document = Document(Image.new('RGBA', (4, 4)))
        document.layers = layers
        document.active = 1
        layer_rows = [2, 1, 0]
        row_by_identity = {document.layers[index].identity: row for row, index in enumerate(layer_rows)}
        layer_list = FakeListbox((0, 2))
        video_list = FakeListbox((0, 1))
        studio = SimpleNamespace(
            doc=document,
            layer_rows=layer_rows,
            layer_row_by_identity=row_by_identity,
            layer_selection_anchor=None,
            selected_layer_ids=set(selected_layers),
            layer_list=layer_list,
            layer_opacity=FakeVar(100),
            video_is_overlay=True,
            video_list=video_list,
            video_rows=[3, 5, 9],
            video_row_by_index={3: 0, 5: 1, 9: 2},
            video_current=5,
            status=FakeVar(''),
            busy=False,
            video_info={'count': 3},
            video_overlay=FakeVar(True),
            only_selected=FakeVar(False),
            keep_ai_preview_before_action=lambda: None,
            start_layer_preview=lambda: None,
            refresh_layers=lambda: None,
            render=lambda: None,
        )
        studio.refresh_layer_selection = lambda: Studio.refresh_layer_selection(studio)
        return studio

    def make_pick_studio(self, layer):
        studio = SimpleNamespace(
            doc=SimpleNamespace(layers=[layer], active=0),
            display_layer_visible=lambda candidate: candidate.visible,
            selected_layer_ids={'before'},
            layers_deselected=False,
            sync_canvas_selection=lambda: None,
        )
        return studio

    def test_pick_skips_pixel_outside_cached_alpha_bounds(self):
        pixels = PixelProbe()
        layer = Layer('Sparse', pixels, identity='sparse')
        layer._alpha_info_cache=(weakref.ref(pixels),(1,1,4,4),False)
        studio = self.make_pick_studio(layer)

        Studio.pick_canvas_layer(studio, (8, 8))

        self.assertEqual(pixels.pixel_reads, 0)
        self.assertEqual(studio.selected_layer_ids, set())
        self.assertTrue(studio.layers_deselected)

    def test_pick_uses_cached_opaque_bounds_without_reading_the_pixel(self):
        pixels = PixelProbe()
        layer = Layer('Opaque', pixels, identity='opaque')
        layer._alpha_info_cache=(weakref.ref(pixels),(0,0,10,10),True)
        studio = self.make_pick_studio(layer)

        Studio.pick_canvas_layer(studio, (8, 8))

        self.assertEqual(pixels.pixel_reads, 0)
        self.assertEqual(studio.selected_layer_ids, {'opaque'})
        self.assertEqual(studio.doc.active, 0)

    def test_pick_still_hits_a_semitransparent_pixel_inside_cached_bounds(self):
        pixels = Image.new('RGBA',(10,10))
        pixels.putpixel((8,8),(20,40,60,1))
        layer = Layer('Semi-transparent',pixels,identity='semi')
        cache_layer_alpha_info(layer)
        studio = self.make_pick_studio(layer)

        Studio.pick_canvas_layer(studio, (8, 8))

        self.assertEqual(studio.selected_layer_ids, {'semi'})
        self.assertEqual(studio.doc.active, 0)

    def test_canvas_ctrl_deselect_uses_index_map_for_remaining_active_layer(self):
        lower = Layer('Lower', Image.new('RGBA',(4,4),(20,30,40,255)), identity='lower')
        upper = Layer('Upper', Image.new('RGBA',(4,4),(50,60,70,255)), identity='upper')
        layers = CountingLayers([lower,upper])
        studio = SimpleNamespace(
            doc=SimpleNamespace(layers=layers,active=1),
            display_layer_visible=lambda layer: layer.visible,
            selected_layer_ids={'lower','upper'},layers_deselected=False,
            layer_row_by_identity={'lower':1,'upper':0},layer_rows=[1,0],
            sync_canvas_selection=lambda: None,
        )
        studio.selected_layer_revision=0
        studio.toggle_layer_identity=MethodType(Studio.toggle_layer_identity,studio)
        studio.selected_layer_indices=lambda include_active_fallback=True: Studio.selected_layer_indices(studio,include_active_fallback)

        Studio.pick_canvas_layer(studio,(1,1),add=True)

        self.assertEqual(studio.selected_layer_ids,{'lower'})
        self.assertEqual(studio.doc.active,0)
        self.assertEqual(layers.iterations,0)

    def test_layer_panel_ctrl_deselect_uses_index_map_for_remaining_active_layer(self):
        lower = Layer('Lower', Image.new('RGBA',(4,4),(20,30,40,255)), identity='lower')
        upper = Layer('Upper', Image.new('RGBA',(4,4),(50,60,70,255)), identity='upper')
        layers = CountingLayers([lower,upper])
        studio = SimpleNamespace(
            doc=SimpleNamespace(layers=layers,active=1),
            layer_list=FakeListbox(nearest_row=0),
            selected_layer_ids={'lower','upper'},layers_deselected=False,
            layer_row_by_identity={'lower':1,'upper':0},layer_rows=[1,0],
            stop_list_autoscroll=lambda: None,
            layer_drag=None,auto_selection=True,video_is_overlay=True,busy=False,
            sync_canvas_selection=lambda: None,
        )
        studio.selected_layer_revision=0
        studio.toggle_layer_identity=MethodType(Studio.toggle_layer_identity,studio)
        studio.selected_layer_indices=lambda include_active_fallback=True: Studio.selected_layer_indices(studio,include_active_fallback)
        event = SimpleNamespace(x=80,y=10,state=4)

        Studio.layer_press(studio,event)

        self.assertEqual(studio.selected_layer_ids,{'lower'})
        self.assertEqual(studio.doc.active,0)
        self.assertEqual(layers.iterations,0)

    def test_sync_canvas_selection_maps_selected_ids_without_scanning_layers(self):
        studio = self.make_studio()
        Studio.refresh_layer_selection(studio)
        Studio.sync_canvas_selection(studio)

        self.assertEqual(studio.layer_list.selected, {0, 1})
        self.assertEqual(studio.video_list.selected, {0, 1})
        self.assertEqual(studio.video_list.active, 1)
        self.assertEqual(studio.video_list.anchor, 1)
        self.assertEqual(studio.doc.layers.iterations, 0)

    def test_video_frame_selection_uses_the_identity_row_map(self):
        studio = self.make_studio(selected_layers=('video:5',))
        studio.video_list = FakeListbox((2,))

        Studio.select_video_frame(studio)

        self.assertEqual(studio.doc.active, 0)
        self.assertEqual(studio.video_current, 9)
        self.assertEqual(studio.selected_layer_ids, {'video:9'})
        self.assertEqual(studio.doc.layers.iterations, 0)

    def test_selected_video_layers_loaded_check_uses_only_identity_map(self):
        studio = self.make_studio(selected_layers=('video:5','video:9'))
        studio.video_deleted=set()

        self.assertTrue(Studio.selected_video_layers_loaded(studio))
        self.assertEqual(studio.doc.layers.iterations,0)

        studio.selected_layer_ids.add('video:12')
        self.assertFalse(Studio.selected_video_layers_loaded(studio))
        studio.selected_layer_ids.remove('video:12')
        studio.video_deleted={5}
        self.assertFalse(Studio.selected_video_layers_loaded(studio))
        studio.video_deleted=set()
        studio.selected_layer_ids.clear()
        self.assertTrue(Studio.selected_video_layers_loaded(studio))
        studio.video_current=12
        self.assertFalse(Studio.selected_video_layers_loaded(studio))

    def test_selecting_loaded_video_layer_avoids_overlay_rebuild(self):
        studio=self.make_studio(selected_layers=())
        studio.only_selected.set(True)
        studio.video_deleted=set()
        studio.video_list=FakeListbox((2,))
        studio.selected_video_layers_loaded=MethodType(Studio.selected_video_layers_loaded,studio)
        calls=[]
        studio.start_layer_preview=lambda:calls.append('preview')
        studio.refresh_video_overlay=lambda **kwargs:calls.append('overlay')
        studio.refresh_layers=lambda:calls.append('layers')
        studio.render=lambda:calls.append('render')

        Studio.select_video_frame(studio)

        self.assertEqual(studio.selected_layer_ids,{'video:9'})
        self.assertEqual(studio.doc.active,0)
        self.assertIn('preview',calls)
        self.assertIn('render',calls)
        self.assertNotIn('overlay',calls)
        self.assertNotIn('layers',calls)
        self.assertEqual(studio.doc.layers.iterations,0)

    def test_selecting_missing_video_layer_keeps_incremental_overlay_load(self):
        studio=self.make_studio(selected_layers=())
        studio.only_selected.set(True)
        studio.video_deleted=set()
        studio.video_list=FakeListbox((2,))
        studio.layer_row_by_identity.pop('video:9')
        studio.selected_video_layers_loaded=MethodType(Studio.selected_video_layers_loaded,studio)
        calls=[]
        studio.refresh_layers=lambda:calls.append('layers')
        studio.refresh_video_overlay=lambda **kwargs:calls.append(kwargs)
        studio.render=lambda:calls.append('render')

        Studio.select_video_frame(studio)

        self.assertIn('layers',calls)
        self.assertIn({'visibility_only':True},calls)
        self.assertNotIn('render',calls)

    def test_empty_frame_selection_keeps_current_frame_active(self):
        studio=self.make_studio(selected_layers=('video:3',))
        studio.only_selected.set(True)
        studio.video_deleted=set()
        studio.video_list=FakeListbox()
        studio.doc.active=0
        studio.selected_video_layers_loaded=MethodType(Studio.selected_video_layers_loaded,studio)
        calls=[]
        studio.refresh_layer_selection=lambda:calls.append('selection')
        studio.refresh_video_overlay=lambda **kwargs:calls.append('overlay')
        studio.render=lambda:calls.append('render')

        Studio.select_video_frame(studio)

        self.assertEqual(studio.selected_layer_ids,set())
        self.assertEqual(studio.doc.active,1)
        self.assertIn('selection',calls)
        self.assertIn('render',calls)
        self.assertNotIn('overlay',calls)

    def test_next_surviving_frame_prefers_current_then_next_then_previous(self):
        rows = [2, 4, 5, 8, 10]

        self.assertEqual(next_surviving_video_frame(rows, 5, {4}), 5)
        self.assertEqual(next_surviving_video_frame(rows, 5, {5, 8}), 10)
        self.assertEqual(next_surviving_video_frame(rows, 10, {10}), 8)
        self.assertEqual(next_surviving_video_frame(rows, 5, set(rows)), None)

    def test_drag_visibility_resolves_only_the_touched_overlay_layer(self):
        layer = Layer('Frame 1', Image.new('RGBA', (4, 4)), identity='video:1')
        layers = CountingLayers([layer])
        document = Document(Image.new('RGBA', (4, 4)))
        document.layers = layers
        video_items = FakeTclVar('video_items', ['[●] Frame 1'])
        layer_items = FakeTclVar('layer_items', ['[●] Frame 1'])
        calls = []
        studio = SimpleNamespace(
            video_info={'count': 1}, video_rows=[1], video_enabled={1},
            video_is_overlay=True, doc=document, visibility_stroke={
                'target': False, 'kind': 'video', 'last': 0, 'missing_layers': False,
            },
            root=SimpleNamespace(tk=FakeTkCall({'video_items': video_items, 'layer_items': layer_items})),
            video_list=FakeListbox(), layer_list=FakeListbox(),
            video_list_items=video_items, layer_list_items=layer_items,
            layer_rows=[0], layer_row_by_identity={'video:1': 0},
            _video_list_enabled={1}, _layer_list_labels=('[●] Frame 1',),
            record_composition_damage=lambda changed, revision: calls.append((changed, revision)),
            schedule=lambda: None,
        )

        Studio.apply_visibility_rows(studio, [0])

        self.assertFalse(layer.visible)
        self.assertEqual(studio.video_enabled, set())
        self.assertEqual(video_items.values, ['[○] Frame 1'])
        self.assertEqual(layer_items.values, ['[○] Frame 1'])
        self.assertEqual(layers.iterations, 0)
        self.assertEqual(len(calls), 1)

    def test_video_visibility_delta_updates_one_layer_without_scanning_stack(self):
        count = 30000
        target = 15000
        layers = CountingLayers([
            SimpleNamespace(identity=f'video:{index}', visible=True, opacity=100, name=f'Frame {index}')
            for index in range(1, count + 1)
        ])
        rows = list(range(count - 1, -1, -1))
        row_by_identity = {layers[index].identity: row for row, index in enumerate(rows)}
        class FakeDocument:
            def __init__(self):
                self.layers=layers;self.active=0;self.composition_revision=0
            @property
            def layer(self):return self.layers[self.active]
            def changed(self,**kwargs):self.composition_revision+=1
        document = FakeDocument()
        label_updates = []
        damage_updates = []
        studio = SimpleNamespace(
            doc=document, layer_rows=rows, layer_row_by_identity=row_by_identity,
            selected_layer_ids={document.layer.identity}, layers_deselected=False,
            only_selected=FakeVar(False), video_current=target, video_enabled=set(),video_is_overlay=True,
            video_deleted=set(), video_rows=list(range(1, count + 1)),
            refresh_layer_visibility_labels=lambda changed: label_updates.extend(changed),
            record_composition_damage=lambda changed, revision: damage_updates.append((changed, revision)),
            refresh_layer_selection=lambda: None, render=lambda: None,
        )

        applied = Studio.apply_video_visibility_delta(studio, [target])

        self.assertTrue(applied)
        self.assertFalse(layers[target - 1].visible)
        self.assertEqual(document.composition_revision, 1)
        self.assertEqual(studio.selected_layer_ids, {f'video:{target}'})
        self.assertEqual(label_updates, [layers[target - 1]])
        self.assertEqual(len(damage_updates), 1)
        self.assertEqual(layers.iterations, 0)


if __name__ == '__main__':
    unittest.main()
