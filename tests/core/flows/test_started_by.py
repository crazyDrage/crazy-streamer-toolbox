import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.flows.started_by import started_by
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestStartedBy(unittest.IsolatedAsyncioTestCase):
    """His 12-09: "I need a variable on `Start · Manual` - where it came from? (test, button, API, ...) - ID"."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.seen: list[dict] = []
        self.actions = ActionRegistry()

        async def record(**params):
            self.seen.append(params)

        self.actions.add("a.record", record)
        self.runner = FlowRunner(self.actions, VariableStore(Path(self.tmp.name) / "variables"))
        node = FlowNode("n1", "a.record", {"came": "${box.start.from}", "id": "${box.start.id}"})
        self.flow = Flow("f", "F", (node,), (FlowWire("start", "out", "n1"),))
        self.runner.register(self.flow)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    async def test_a_live_button_gives_from_and_its_id(self) -> None:
        came = started_by.set(("button", "button_3"))
        try:
            await self.actions.run("flow.f")
        finally:
            started_by.reset(came)
        self.assertEqual([{"came": "button", "id": "button_3"}], self.seen)

    async def test_the_api_and_the_toolbox(self) -> None:
        came = started_by.set(("api", ""))
        try:
            await self.actions.run("flow.f")
        finally:
            started_by.reset(came)
        await self.actions.run("flow.f")  # nothing set: the toolbox (the Flows page's Run)
        self.assertEqual([{"came": "api", "id": ""}, {"came": "toolbox", "id": ""}], self.seen)

    async def test_a_test_run(self) -> None:
        await self.runner.test_run(self.flow)
        self.assertEqual([{"came": "test", "id": ""}], self.seen)

    async def test_run_by_another_flow_keeps_the_button(self) -> None:
        outer = FlowNode("o1", "flow.f")
        self.runner.register(Flow("outer", "Outer", (outer,), (FlowWire("start", "out", "o1"),)))
        came = started_by.set(("button", "button_1"))
        try:
            await self.actions.run("flow.outer")
        finally:
            started_by.reset(came)
        self.assertEqual([{"came": "flow", "id": "button_1"}], self.seen)


if __name__ == "__main__":
    unittest.main()
