import unittest
from types import SimpleNamespace

from lasso_modes import (
    LASSO_INDEPENDENT_TOOL,
    LASSO_SHARED_TOOL,
    LEGACY_LASSO_TOOL,
    is_lasso_tool,
    lasso_tool_for_scope,
)
from lasso_angles import LassoAngleUI
from tool_icons import TOOLS


class LassoModesTests(unittest.TestCase):
    def test_scope_maps_to_visible_tool(self):
        self.assertEqual(lasso_tool_for_scope(False), LASSO_SHARED_TOOL)
        self.assertEqual(lasso_tool_for_scope(True), LASSO_INDEPENDENT_TOOL)

    def test_legacy_name_remains_accepted(self):
        for name in (LEGACY_LASSO_TOOL, LASSO_SHARED_TOOL, LASSO_INDEPENDENT_TOOL):
            self.assertTrue(is_lasso_tool(name))
        self.assertFalse(is_lasso_tool('Bacchetta magica'))

    def test_toolbox_has_both_scopes_and_no_duplicate_legacy_entry(self):
        self.assertIn(LASSO_SHARED_TOOL, TOOLS)
        self.assertIn(LASSO_INDEPENDENT_TOOL, TOOLS)
        self.assertNotIn(LEGACY_LASSO_TOOL, TOOLS)

    def test_angle_constraint_accepts_both_visible_lasso_tools(self):
        for name in (LASSO_SHARED_TOOL, LASSO_INDEPENDENT_TOOL, LEGACY_LASSO_TOOL):
            studio = SimpleNamespace(tool=SimpleNamespace(get=lambda: name), lasso_key_space=True)
            self.assertTrue(LassoAngleUI.lasso_angle_active(studio))


if __name__ == '__main__':
    unittest.main()
