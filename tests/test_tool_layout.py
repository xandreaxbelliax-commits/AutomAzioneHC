import unittest

from tool_layout import drag_threshold_reached,normalize_tool_order,reorder_tool


class ToolLayoutTests(unittest.TestCase):
    def test_normalize_preserves_saved_order_and_appends_new_tools(self):
        self.assertEqual(normalize_tool_order(['C','A','C','unknown'],['A','B','C']),['C','A','B'])

    def test_drag_moves_source_to_target_slot(self):
        self.assertEqual(reorder_tool(['A','B','C','D'],'A','C'),['B','C','A','D'])
        self.assertEqual(reorder_tool(['A','B','C','D'],'D','B'),['A','D','B','C'])

    def test_unknown_or_same_drop_does_not_change_order(self):
        order=['A','B']
        self.assertEqual(reorder_tool(order,'X','B'),order)
        self.assertEqual(reorder_tool(order,'A','A'),order)
        self.assertEqual(order,['A','B'])

    def test_release_position_can_confirm_drag_when_motion_events_are_sparse(self):
        self.assertFalse(drag_threshold_reached((10,10),(13,12)))
        self.assertTrue(drag_threshold_reached((10,10),(15,10)))
        self.assertTrue(drag_threshold_reached((10,10),(10,16)))


if __name__=='__main__':
    unittest.main()
