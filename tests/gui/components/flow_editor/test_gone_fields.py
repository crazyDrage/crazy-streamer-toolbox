import unittest

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft
from streamer_toolbox.gui.components.flow_editor.gone_fields import remove_gone_fields
from streamer_toolbox.gui.components.flow_editor.node_draft import NodeDraft


async def change_scene(*, save_pos="false", model_name, obs_scene, model_move_time="1.0"):
    return None


async def switch_scene(*, scene):
    return None


class TestGoneFields(unittest.TestCase):
    """His 11-28: obs scene - human's box for change scene and model position kept Position value name, an input
    that flow no longer has, and it looked like it still did something."""

    def setUp(self) -> None:
        self.actions = ActionRegistry()
        self.actions.add("flow.change_scene", change_scene, label="change scene and model position")
        self.actions.add("obs.switch_scene", switch_scene, label="Switch scene")

    def test_a_flow_box_loses_the_inputs_its_flow_dropped(self) -> None:
        box = NodeDraft("n1", "flow.change_scene", {"model_name": "${box.n2}", "obs_scene": "${box.input.s}",
                                                    "position_value_name": "${box.input.pos_value_name}"})
        draft = FlowDraft("f", "F", nodes=[box])
        lines = remove_gone_fields(draft, self.actions)
        self.assertEqual(box.params, {"model_name": "${box.n2}", "obs_scene": "${box.input.s}"})
        self.assertEqual(lines, ["n1 · change scene and model position: Position value name"])

    def test_a_box_that_fits_its_flow_stays_as_it_is(self) -> None:
        box = NodeDraft("n3", "flow.change_scene", {"save_pos": "true", "obs_scene": "Desk"})
        draft = FlowDraft("f", "F", nodes=[box])
        self.assertEqual(remove_gone_fields(draft, self.actions), [])
        self.assertEqual(box.params, {"save_pos": "true", "obs_scene": "Desk"})

    def test_other_boxes_and_boxes_of_a_deleted_flow_are_left_alone(self) -> None:
        other = NodeDraft("n1", "obs.switch_scene", {"scene": "Desk", "extra": "x"})
        deleted = NodeDraft("n2", "flow.gone", {"anything": "1"})
        draft = FlowDraft("f", "F", nodes=[other, deleted])
        self.assertEqual(remove_gone_fields(draft, self.actions), [])
        self.assertEqual(other.params, {"scene": "Desk", "extra": "x"})
        self.assertEqual(deleted.params, {"anything": "1"})


if __name__ == "__main__":
    unittest.main()
