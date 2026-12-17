import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_input import FlowInput
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestTempVariable(unittest.IsolatedAsyncioTestCase):
    """His 12-13: "a temp variable box, which will set the variable with a trigger. The output stays the same until
    it get overwritten with a trigger"."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.variables = VariableStore(Path(self.tmp.name) / "variables")
        self.actions = ActionRegistry()
        self.seen: list = []

        async def record(seen):
            self.seen.append(seen)

        self.actions.add("a.record", record)
        LogicActions(self.variables).add_to(self.actions)
        self.runner = FlowRunner(self.actions, self.variables)
        # reads the temp variable first, then sets it: each run sees what the run before set
        nodes = (FlowNode("r", "a.record", {"seen": "${box.t}"}), FlowNode("t", "var.temp", {"value": "${input.v}"}))
        self.flow = Flow("f", "F", nodes, (FlowWire("start", "out", "r"), FlowWire("r", "done", "t")),
                         inputs=(FlowInput("v", ""),))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    async def test_its_value_stays_until_the_run_wire_sets_it_again(self) -> None:
        for value in ("first", "second", 3):
            await self.runner.run(self.flow, inputs={"v": value})
        self.assertEqual(["", "first", "second"], self.seen)

    async def test_after_it_ran_in_this_run_it_gives_the_new_value(self) -> None:
        nodes = (FlowNode("t", "var.temp", {"value": "7"}), FlowNode("r", "a.record", {"seen": "${box.t}"}))
        flow = Flow("g", "G", nodes, (FlowWire("start", "out", "t"), FlowWire("t", "done", "r")))
        await self.runner.run(flow)
        self.assertEqual([7], self.seen)  # typed by hand: read for what it holds

    async def test_each_flow_has_its_own(self) -> None:
        await self.runner.run(self.flow, inputs={"v": "mine"})
        other = Flow("other", "Other", self.flow.nodes, self.flow.wires, inputs=self.flow.inputs)
        await self.runner.run(other, inputs={"v": "x"})
        self.assertEqual(["", ""], self.seen)


if __name__ == "__main__":
    unittest.main()
