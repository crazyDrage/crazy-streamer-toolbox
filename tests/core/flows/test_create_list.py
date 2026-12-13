import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.data.list_actions import ListActions
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestCreateList(unittest.IsolatedAsyncioTestCase):
    """His 12-07: "We are missing a `create list` box similar to the `Objects · Create object` box"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        actions = ActionRegistry()
        variables = VariableStore(Path(self._dir.name) / "variables")
        LogicActions(variables).add_to(actions)
        ListActions(variables).add_to(actions)
        self.runner = FlowRunner(actions, variables)

    def tearDown(self) -> None:
        self._dir.cleanup()

    async def _made(self, flow: Flow, **inputs) -> list:
        results = await self.runner.run(flow, inputs=inputs)
        return next(r["result"] for r in results if r["action"] == "logic.end")["made"]

    async def test_a_for_each_builds_up_one_list_and_a_removal_changes_it(self) -> None:
        nodes = (FlowNode("n1", "list.create", {"value_1": "first", "value_2": ""}),
                 FlowNode("n2", "logic.for_each", {"items": '["a", "b", "c"]'}),
                 FlowNode("n3", "list.insert", {"items": "${box.n1}", "value": "${box.n2.item}"}),
                 FlowNode("n5", "list.remove_at", {"items": "${box.n1}", "position": 1}),
                 FlowNode("n4", "logic.end", {"made": "${box.n1}"}))
        wires = (FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n2"), FlowWire("n2", "each", "n3"),
                 FlowWire("n2", "done", "n5"), FlowWire("n5", "done", "n4"))
        self.assertEqual(["a", "b", "c"], await self._made(Flow("f", "F", nodes, wires)))  # "first" taken out

    async def test_remove_at_position_gives_the_value_it_took_out_too(self) -> None:
        """His 12-12: "should give out the item removed, because I need it"; the list stays its result."""
        nodes = (FlowNode("n1", "list.create", {"value_1": "Just_chatting", "value_2": "Gaming"}),
                 FlowNode("n5", "list.remove_at", {"items": "${box.n1}", "position": 1}),
                 FlowNode("n4", "logic.end", {"made": "${box.n5}", "removed": "${box.n5.removed}",
                                              "kept": "${box.n1}"}))
        wires = (FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n5"), FlowWire("n5", "done", "n4"))
        results = await self.runner.run(Flow("f", "F", nodes, wires))
        end = next(r["result"] for r in results if r["action"] == "logic.end")
        self.assertEqual((["Gaming"], "Just_chatting", ["Gaming"]), (end["made"], end["removed"], end["kept"]))

    async def test_without_a_run_wire_insert_still_just_gives_a_value(self) -> None:
        nodes = (FlowNode("n1", "list.create", {"value_1": "x"}),
                 FlowNode("n3", "list.insert", {"items": "${box.n1}", "value": "y"}),
                 FlowNode("n4", "logic.end", {"made": "${box.n3}", "kept": "${box.n1}"}))
        results = await self.runner.run(Flow("f", "F", nodes, (FlowWire("start", "out", "n4"),)))
        end = next(r["result"] for r in results if r["action"] == "logic.end")
        self.assertEqual((["x", "y"], ["x"]), (end["made"], end["kept"]))  # read as a value: no write back


if __name__ == "__main__":
    unittest.main()
