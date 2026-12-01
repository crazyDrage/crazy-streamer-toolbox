import asyncio
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.data.object_actions import ObjectActions
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.variables.variable_store import VariableStore


def loop_flow(items: str = '["a", "b", "c"]', wait: bool = False) -> Flow:
    """Start → Create object → For each: Set in object (item: its number) → done: End with the object."""
    nodes = [FlowNode("n1", "object.create", {"start": 0}),
             FlowNode("n2", "logic.for_each", {"items": items}),
             FlowNode("n3", "object.set", {"object": "${box.n1}", "key": "${box.n2.item}",
                                           "value": "${box.n2.number}"}),
             FlowNode("n4", "logic.end", {"made": "${box.n1}"})]
    wires = [FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n2"), FlowWire("n2", "done", "n4")]
    if wait:  # the round waits, so two runs of the flow overlap
        nodes.append(FlowNode("n5", "logic.wait", {"seconds": 0.02}))
        wires += [FlowWire("n2", "each", "n5"), FlowWire("n5", "done", "n3")]
    else:
        wires.append(FlowWire("n2", "each", "n3"))
    return Flow("f", "F", tuple(nodes), tuple(wires))


class TestCreateObject(unittest.IsolatedAsyncioTestCase):
    """His 12-01: Create object runs before the loop, Set in object (run on a wire) adds to it each round."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.actions = ActionRegistry()
        variables = VariableStore(Path(self._dir.name) / "variables")
        LogicActions(variables).add_to(self.actions)
        ObjectActions().add_to(self.actions)
        self.runner = FlowRunner(self.actions, variables)

    def tearDown(self) -> None:
        self._dir.cleanup()

    async def _made(self, flow: Flow, **inputs) -> dict:
        results = await self.runner.run(flow, inputs=inputs)
        return next(r["result"] for r in results if r["action"] == "logic.end")["made"]

    async def test_a_for_each_builds_up_one_object(self) -> None:
        self.assertEqual({"start": 0, "a": 1, "b": 2, "c": 3}, await self._made(loop_flow()))

    async def test_each_run_has_its_own(self) -> None:
        flow = loop_flow(items="${box.input.items}", wait=True)
        first, second = await asyncio.gather(self._made(flow, items=["a", "b"]), self._made(flow, items=["x"]))
        self.assertEqual(({"start": 0, "a": 1, "b": 2}, {"start": 0, "x": 1}), (first, second))

    async def test_rounds_alongside_add_to_the_same_object(self) -> None:
        flow = loop_flow()
        flow = Flow("f", "F", flow.nodes, flow.wires + (FlowWire("n3", "done", "n2", "next"),))
        self.assertEqual({"start": 0, "a": 1, "b": 2, "c": 3}, await self._made(flow))

    async def test_set_in_object_without_a_wire_changes_nothing(self) -> None:
        """Read by a field, as before: it gives the new object, the Create object stays as it is."""
        nodes = (FlowNode("n1", "object.create", {}),
                 FlowNode("n3", "object.set", {"object": "${box.n1}", "key": "k", "value": 1}),
                 FlowNode("n4", "logic.end", {"made": "${box.n1}", "set": "${box.n3}"}))
        flow = Flow("f", "F", nodes, (FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n4")))
        results = await self.runner.run(flow)
        self.assertEqual({"made": {}, "set": {"k": 1}},
                         next(r["result"] for r in results if r["action"] == "logic.end"))

    async def test_not_run_on_a_wire_it_is_made_the_first_time_it_is_read_then_kept(self) -> None:
        flow = loop_flow()
        flow = Flow("f", "F", flow.nodes, (FlowWire("start", "out", "n2"),) + tuple(
            w for w in flow.wires if w.source != "start" and w.target != "n2"))
        self.assertEqual({"start": 0, "a": 1, "b": 2, "c": 3}, await self._made(flow))


if __name__ == "__main__":
    unittest.main()
