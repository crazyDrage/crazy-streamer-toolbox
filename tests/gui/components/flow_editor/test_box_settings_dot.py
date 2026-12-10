import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.data.object_actions import ObjectActions
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.variables.variable_store import VariableStore
from streamer_toolbox.gui.components.flow_editor.box_dots import BoxDots
from streamer_toolbox.gui.components.flow_editor.drawflow_graph import ROW, SETTINGS_GAP, DrawflowGraph
from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft
from streamer_toolbox.gui.components.flow_editor.node_draft import NodeDraft


async def _tint(color: str = "red", parts: str = "", picked: str = "", lighting: float = 1.0) -> dict:
    return {"parts_tinted": 3}


class TestBoxSettingsDot(unittest.TestCase):
    """His 12-08: the "Give its settings" switch gives the box one more orange dot, `settings`, at the bottom of
    the box with a bit of distance from the last output."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        actions = ActionRegistry()
        variables = VariableStore(Path(self._dir.name) / "variables.json")
        LogicActions(variables).add_to(actions)
        ObjectActions().add_to(actions)
        actions.add("vts.tint", _tint, outputs={"parts_tinted": "number"})
        self.draft = FlowDraft("f", "F", nodes=[
            NodeDraft("n1", "vts.tint", {}, gives_settings=True),
            NodeDraft("n2", "object.values", {"object": "${box.n1.@settings}"}),
            NodeDraft("n3", "vts.tint", {})])
        self.dots = BoxDots(actions, FlowRunner(actions, variables), self.draft)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_the_switch_adds_a_settings_dot_last(self) -> None:
        self.assertEqual(("@settings", "settings"), self.dots.data_outputs(self.draft.node("n1"))[-1])
        self.assertNotIn("@settings", [f for f, _ in self.dots.data_outputs(self.draft.node("n3"))])
        self.assertEqual("object", self.dots.output_kind("n1", "@settings"))
        self.assertIn("${box.n1.@settings}", self.dots.wire_sources(self.draft.node("n3")))

    def test_object_values_shows_a_dot_per_field_before_it_ever_ran(self) -> None:
        self.assertEqual(["", "color", "parts", "picked", "lighting"],
                         [f for f, _ in self.dots.data_outputs(self.draft.node("n2"))])

    def test_it_sits_on_its_own_row_at_the_bottom_after_a_gap(self) -> None:
        graph = DrawflowGraph(self.dots.ports, self.dots.title, self.dots.data_inputs, self.dots.data_outputs)
        box = graph.build(self.draft)["drawflow"]["Home"]["data"]["2"]
        # 4 fields on the left: rows 0 (title) to 4; its natural place is the 4th output (done, result,
        # parts_tinted, settings), so it moves down from row 3 to row 5, plus the gap
        self.assertEqual((5 - 3) * ROW + SETTINGS_GAP, box["data"]["settings_push"])
        self.assertIn("tb-settings-gap", box["html"])
        self.assertEqual(0, graph.build(self.draft)["drawflow"]["Home"]["data"]["4"]["data"]["settings_push"])


if __name__ == "__main__":
    unittest.main()
