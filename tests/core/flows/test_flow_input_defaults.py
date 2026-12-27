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

INPUTS = (FlowInput("plug_nr", "1"), FlowInput("on", "true", kind="yes_no"), FlowInput("level", "0.5", kind="number"),
          FlowInput("odd", "maybe", kind="yes_no"))


class TestFlowInputDefaults(unittest.IsolatedAsyncioTestCase):
    """His 12-21: a flow's box whose Yes / no switch was never flipped gave the flow the text "true" (the
    input's default as typed), so the plug strip got "on": "true"; flipped off and on it got yes."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        variables = VariableStore(Path(self.tmp.name) / "variables.json")
        self.calls: list[dict] = []
        self.actions = ActionRegistry()

        async def record(**params):
            self.calls.append(params)

        self.actions.add("a.record", record)
        LogicActions(variables).add_to(self.actions)
        self.runner = FlowRunner(self.actions, variables)
        node = FlowNode("r", "a.record", {"nr": "${input.plug_nr}", "on": "${input.on}", "level": "${input.level}",
                                          "odd": "${input.odd}"})
        self.inner = Flow("plug", "Plug", (node,), (FlowWire("start", "out", "r"),), inputs=INPUTS)
        self.runner.register(self.inner)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    async def _outer(self, params: dict) -> dict:
        await self.runner.run(Flow("outer", "Outer", (FlowNode("p", "flow.plug", params),),
                                   (FlowWire("start", "out", "p"),)))
        return self.calls[-1]

    async def test_a_switch_never_flipped_gives_yes_not_the_text(self) -> None:
        got = await self._outer({"plug_nr": "1"})
        self.assertIs(got["on"], True)
        self.assertEqual(got["level"], 0.5)
        self.assertEqual(got["nr"], "1")  # a text input stays text

    async def test_a_saved_value_still_counts(self) -> None:
        self.assertIs((await self._outer({"plug_nr": "1", "on": False}))["on"], False)

    async def test_a_default_that_does_not_fit_its_kind_stays_as_typed(self) -> None:
        self.assertEqual((await self._outer({}))["odd"], "maybe")

    async def test_run_on_its_own_and_test_box_get_the_kind_too(self) -> None:
        await self.runner.run(self.inner)
        self.assertIs(self.calls[-1]["on"], True)
        await self.runner.run_node(self.inner, self.inner.nodes[0])
        self.assertIs(self.calls[-1]["on"], True)

    def test_the_box_shows_the_default_as_its_kind(self) -> None:
        import inspect
        parameters = inspect.signature(self.actions.get("flow.plug").handler).parameters
        self.assertIs(parameters["on"].default, True)
        self.assertEqual(parameters["plug_nr"].default, "1")
