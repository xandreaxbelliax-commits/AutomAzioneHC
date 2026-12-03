import unittest

from automation_presets import (
    add_step,
    default_preset,
    insert_workflow_step,
    move_step,
    normalize_step_order,
    normalize_workflow,
    remove_step,
    validate_preset,
)


class AutomationStepOrderTests(unittest.TestCase):
    def test_default_has_control_enabled_and_generic_repeated_deletions(self):
        preset = default_preset()
        workflow = preset["workflow"]

        self.assertTrue(preset["control"])
        self.assertEqual(
            [step["action"] for step in workflow],
            ["recognize", "invert", "delete", "select_layer", "invert", "expand", "delete", "repeat_cleanup"],
        )
        self.assertEqual([step["count"] for step in workflow if step["action"] == "delete"], [3, 1])
        self.assertFalse(next(step for step in workflow if step["action"] == "repeat_cleanup")["enabled"])

    def test_old_presets_migrate_first_and_second_delete_to_generic_rows(self):
        config = {
            "step_order": ["recognize", "delete_first", "select_layer", "delete_second"],
            "steps": {"delete_first": True, "delete_second": False, "select_layer": True},
            "first_count": 3,
            "second_count": 7,
        }

        workflow = normalize_workflow(config)
        deletes = [step for step in workflow if step["action"] == "delete"]
        self.assertEqual([step["count"] for step in deletes], [3, 7])
        self.assertEqual([step["enabled"] for step in deletes], [True, False])
        self.assertEqual(normalize_step_order(config), [step["id"] for step in workflow])

    def test_workflow_allows_unlimited_cancellations_and_keeps_each_count(self):
        config = {"workflow": [
            {"id": "recognize", "action": "recognize", "enabled": True},
            *[
                {"id": f"delete_{index}", "action": "delete", "enabled": True, "count": index}
                for index in range(1, 8)
            ],
        ]}

        workflow = normalize_workflow(config)

        self.assertEqual([step["count"] for step in workflow if step["action"] == "delete"], list(range(1, 8)))

    def test_add_and_insert_step_at_chosen_one_based_position(self):
        order = ["recognize", "delete_1", "select_layer"]
        self.assertEqual(add_step(order, "delete"), [*order, "delete"])
        row = {"id": "delete_2", "action": "delete", "enabled": True, "count": 1}
        inserted = insert_workflow_step(
            [{"id": item, "action": "delete" if item.startswith("delete") else item} for item in order],
            row,
            3,
        )
        self.assertEqual([item["id"] for item in inserted], ["recognize", "delete_1", "delete_2", "select_layer"])

    def test_move_remove_and_recognition_pinning(self):
        order = ["recognize", "delete_1", "delete_2"]
        self.assertEqual(move_step(order, 2, -1), ["recognize", "delete_2", "delete_1"])
        self.assertEqual(remove_step(order, 1), ["recognize", "delete_2"])
        self.assertEqual(move_step(order, 0, 1), order)
        self.assertEqual(remove_step(order, 0), order)

    def test_validation_derives_action_flags_from_workflow(self):
        preset = validate_preset({"workflow": [
            {"id": "recognize", "action": "recognize", "enabled": True},
            {"id": "delete_1", "action": "delete", "enabled": False, "count": 4},
            {"id": "contract", "action": "contract", "enabled": True},
        ]})

        self.assertFalse(preset["steps"]["delete"])
        self.assertTrue(preset["steps"]["contract"])
        self.assertTrue(preset["steps"]["recognize"])


if __name__ == "__main__":
    unittest.main()
