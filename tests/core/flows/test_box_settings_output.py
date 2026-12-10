import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.variables.variable_store import VariableStore

TINTED = []


async def _tint(color: str = "red", parts: str = "", picked: str = "", lighting: float = 1.0) -> dict:
    TINTED.append((color, parts, picked, lighting))
    return {"parts_tinted": 3}


async def _reset() -> None:
    return None


class TestBoxSettingsOutput(unittest.IsolatedAsyncioTestCase):
    """His 12-08: a switch on every box that gives one more output, `settings`: every input it ran with, to be
    saved, split with Object values and given to the next box (Tint model's color, parts, picked, lighting)."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        TINTED.clear()
        actions = ActionRegistry()
        self.variables = VariableStore(Path(self._dir.name) / "variables")
        LogicActions(self.variables).add_to(actions)
        actions.add("vts.tint", _tint)
        actions.add("vts.reset", _reset)
        self.runner = FlowRunner(actions, self.variables)

    def tearDown(self) -> None:
        self._dir.cleanup()

    async def _end(self, nodes: tuple[FlowNode, ...], wires: tuple[FlowWire, ...]) -> dict:
        results = await self.runner.run(Flow("f", "F", nodes, wires))
        return next(r["result"] for r in results if r["action"] == "logic.end")

    async def test_it_gives_every_field_filled_in_with_the_defaults_for_empty_ones(self) -> None:
        nodes = (FlowNode("n0", "logic.value", {"values": {"c": "FF8800"}}),
                 FlowNode("n1", "vts.tint", {"color": "${box.n0.c}", "parts": "hair"}, gives_settings=True),
                 FlowNode("n2", "logic.end", {"settings": "${box.n1.@settings}", "color": "${box.n1.@settings.color}",
                                              "tinted": "${box.n1.parts_tinted}"}))
        wires = (FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n2"))
        end = await self._end(nodes, wires)
        self.assertEqual({"color": "FF8800", "parts": "hair", "picked": "", "lighting": 1.0}, end["settings"])
        self.assertEqual(("FF8800", 3), (end["color"], end["tinted"]))  # its own result stays as it was

    async def test_saved_settings_put_the_same_tint_back_in_the_next_box(self) -> None:
        save = (FlowNode("n1", "vts.tint", {"color": "blue", "picked": "ArtMesh3", "lighting": 0.5},
                         gives_settings=True),
                FlowNode("n2", "var.set", {"name": "tint", "value": "${box.n1.@settings}"}))
        await self.runner.run(Flow("s", "S", save, (FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n2"))))
        load = (FlowNode("n1", "var.get", {"name": "tint"}),
                FlowNode("n2", "vts.tint", {"color": "${box.n1.color}", "parts": "${box.n1.parts}",
                                            "picked": "${box.n1.picked}", "lighting": "${box.n1.lighting}"}))
        await self.runner.run(Flow("l", "L", load, (FlowWire("start", "out", "n2"),)))
        self.assertEqual([("blue", "", "ArtMesh3", 0.5)] * 2, TINTED)

    async def test_a_box_that_gives_nothing_still_gives_its_settings(self) -> None:
        nodes = (FlowNode("n1", "vts.reset", {}, gives_settings=True),
                 FlowNode("n2", "logic.end", {"settings": "${box.n1.@settings}"}))
        end = await self._end(nodes, (FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n2")))
        self.assertEqual({}, end["settings"])

    async def test_without_the_switch_it_says_how_to_get_them(self) -> None:
        nodes = (FlowNode("n1", "vts.tint", {}), FlowNode("n2", "logic.end", {"settings": "${box.n1.@settings}"}))
        with self.assertRaisesRegex(Exception, "Give its settings"):
            await self.runner.run(Flow("f", "F", nodes, (FlowWire("start", "out", "n1"),
                                                         FlowWire("n1", "done", "n2"))))

    def test_the_switch_is_kept_in_the_flow_file(self) -> None:
        store = FlowStore(Path(self._dir.name) / "flows")
        store.save(Flow("f", "F", (FlowNode("n1", "vts.tint", {}, gives_settings=True), FlowNode("n2", "vts.tint"))))
        nodes = store.read("f").nodes
        self.assertEqual((True, False), (nodes[0].gives_settings, nodes[1].gives_settings))


if __name__ == "__main__":
    unittest.main()
