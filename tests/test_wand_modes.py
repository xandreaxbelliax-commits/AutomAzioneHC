import unittest

from wand_modes import (LEGACY_WAND_TOOL,WAND_SHARED_TOOL,WAND_INDEPENDENT_TOOL,
                        WAND_TOOLS,is_wand_tool,wand_tool_for_scope,
                        independent_scope_for_wand)


class WandModeTests(unittest.TestCase):
    def test_exposes_shared_and_per_layer_tools(self):
        self.assertEqual(WAND_TOOLS,(WAND_SHARED_TOOL,WAND_INDEPENDENT_TOOL))
        self.assertFalse(independent_scope_for_wand(WAND_SHARED_TOOL))
        self.assertTrue(independent_scope_for_wand(WAND_INDEPENDENT_TOOL))

    def test_legacy_name_remains_recognized(self):
        self.assertTrue(is_wand_tool(LEGACY_WAND_TOOL))
        self.assertIsNone(independent_scope_for_wand(LEGACY_WAND_TOOL))

    def test_scope_maps_to_matching_toolbar_tool(self):
        self.assertEqual(wand_tool_for_scope(False),WAND_SHARED_TOOL)
        self.assertEqual(wand_tool_for_scope(True),WAND_INDEPENDENT_TOOL)


if __name__=='__main__':
    unittest.main()
