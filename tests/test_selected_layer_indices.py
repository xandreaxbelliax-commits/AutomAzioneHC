import unittest
from types import SimpleNamespace

from app import Studio


class CountingLayers(list):
    def __init__(self, values):
        super().__init__(values)
        self.iterations = 0

    def __iter__(self):
        self.iterations += 1
        return super().__iter__()


class CountingRowMap(dict):
    def __init__(self, values):
        super().__init__(values)
        self.lookups = 0

    def get(self, key, default=None):
        self.lookups += 1
        return super().get(key, default)


class Flag:
    def __init__(self,value): self.value=value
    def get(self): return self.value


class FakeAfterRoot:
    def __init__(self):
        self.next_id=0;self.callbacks={};self.delays=[];self.cancelled=[]
    def after(self,delay,callback):
        self.next_id+=1;self.callbacks[self.next_id]=callback;self.delays.append(delay);return self.next_id
    def after_cancel(self,identifier):self.cancelled.append(identifier)


class SelectedLayerIndicesTests(unittest.TestCase):
    def make_studio(self, count, selected, active, deselected=False):
        layers = CountingLayers([SimpleNamespace(identity=f'layer:{i}') for i in range(count)])
        rows = list(range(count - 1, -1, -1))
        row_by_identity = {layers[index].identity: row for row, index in enumerate(rows)}
        return SimpleNamespace(
            doc=SimpleNamespace(layers=layers, active=active),
            layer_rows=rows,
            layer_row_by_identity=row_by_identity,
            selected_layer_ids=set(selected),
            selected_layer_revision=0,
            layers_deselected=deselected,
        )

    def test_resolves_selected_indices_without_scanning_the_layer_stack(self):
        studio = self.make_studio(1000, {'layer:940', 'layer:12', 'missing'}, 500)

        self.assertEqual(Studio.selected_layer_indices(studio), [12, 940])
        self.assertEqual(studio.doc.layers.iterations, 0)

    def test_keeps_active_layer_fallback_and_explicit_empty_selection(self):
        studio = self.make_studio(5, {'missing'}, 3)
        self.assertEqual(Studio.selected_layer_indices(studio), [3])
        studio.layers_deselected = True
        self.assertEqual(Studio.selected_layer_indices(studio), [])

    def test_can_skip_active_layer_fallback_for_filtered_composites(self):
        studio = self.make_studio(5, set(), 3)

        self.assertEqual(Studio.selected_layer_indices(studio, include_active_fallback=False), [])
        self.assertEqual(studio.doc.layers.iterations, 0)

    def test_selected_indices_reuses_ordered_mapping_until_selection_changes(self):
        layers = [SimpleNamespace(identity=f'layer:{i}') for i in range(8)]
        rows = list(range(7, -1, -1))
        row_map = CountingRowMap({layers[index].identity: row for row, index in enumerate(rows)})
        studio = SimpleNamespace(
            doc=SimpleNamespace(layers=layers, active=0), layer_rows=rows,
            layer_row_by_identity=row_map, selected_layer_ids={'layer:1', 'layer:6'},
            selected_layer_revision=3, layers_deselected=False,
        )

        first = Studio.selected_layer_indices(studio)
        first_lookups = row_map.lookups
        second = Studio.selected_layer_indices(studio)

        self.assertEqual(first, [1, 6])
        self.assertEqual(second, first)
        self.assertIsNot(first, second)
        self.assertEqual(row_map.lookups, first_lookups)

        studio.selected_layer_ids.add('layer:3')
        studio.selected_layer_revision += 1
        self.assertEqual(Studio.selected_layer_indices(studio), [1, 3, 6])

    def test_selected_indices_cache_tracks_layer_order_and_active_fallback(self):
        studio = self.make_studio(5, {'layer:3', 'layer:4'}, 2)
        self.assertEqual(Studio.selected_layer_indices(studio), [3, 4])

        studio.doc.layers.reverse()
        studio.layer_rows = [4, 3, 2, 1, 0]
        studio.layer_row_by_identity = {
            studio.doc.layers[index].identity: row
            for row, index in enumerate(studio.layer_rows)
        }
        self.assertEqual(Studio.selected_layer_indices(studio), [0, 1])

        studio.selected_layer_ids.clear()
        studio.selected_layer_revision += 1
        studio.layers_deselected = False
        self.assertEqual(Studio.selected_layer_indices(studio), [2])
        studio.doc.active = 4
        self.assertEqual(Studio.selected_layer_indices(studio), [4])

    def test_zoom_signature_tracks_selection_changes_with_revision(self):
        studio=Studio.__new__(Studio)
        studio.selected_layer_ids={'frame:1'}
        studio.only_selected=Flag(True)
        studio.doc=SimpleNamespace(selection=None,selection_revision=0)
        studio.preview_selection=Flag(False);studio.show_delete_area=Flag(False)
        studio.delete_colors_opaque=Flag(False);studio.show_unselected=Flag(False)
        studio.deletion_color_enabled=[Flag(True) for _ in range(10)]
        studio.deletion_detail=Flag(10);studio.selection_animation=Flag(True)

        first=Studio.zoom_preview_mode_signature(studio)
        revision=studio.selected_layer_revision
        studio.toggle_layer_identity('frame:2')
        second=Studio.zoom_preview_mode_signature(studio)

        self.assertEqual(studio.selected_layer_revision,revision+1)
        self.assertNotEqual(first,second)
        self.assertEqual(studio.selected_layer_ids,{'frame:1','frame:2'})
        studio.selected_layer_ids &= {'frame:1'}
        third=Studio.zoom_preview_mode_signature(studio)
        self.assertEqual(studio.selected_layer_revision,revision+2)
        self.assertNotEqual(second,third)
        self.assertEqual(studio.selected_layer_ids,{'frame:1'})

    def test_zoom_preview_debounces_to_one_exact_redraw_after_quiet_period(self):
        root=FakeAfterRoot();scheduled=[]
        studio=SimpleNamespace(
            zoom_preview_timer=None,last_display_geometry=None,
            zoom_preview_display_pixels=None,cursor_pixels=None,zoom_preview_source=None,
            root=root,schedule=lambda:scheduled.append(True),
        )

        timers=[]
        for _ in range(5):
            Studio.start_view_preview(studio)
            timers.append(studio.zoom_preview_timer)

        self.assertEqual(root.delays,[300]*5)
        self.assertEqual(root.cancelled,timers[:-1])
        self.assertFalse(scheduled)
        root.callbacks[timers[-1]]()
        self.assertIsNone(studio.zoom_preview_timer)
        self.assertIsNone(studio.zoom_preview_source)
        self.assertEqual(scheduled,[True])


if __name__ == '__main__':
    unittest.main()
