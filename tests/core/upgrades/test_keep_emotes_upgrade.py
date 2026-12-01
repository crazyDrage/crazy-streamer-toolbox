import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.data.object_actions import ObjectActions
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.media.media_actions import MediaActions
from streamer_toolbox.core.media.media_buffer import MediaBuffer
from streamer_toolbox.core.upgrades.keep_emotes_upgrade import KeepEmotesUpgrade
from streamer_toolbox.core.variables.variable_store import VariableStore
from tests.fakes.fake_media_web import FakeMediaWeb

KAPPA, WAVE = "https://example.com/kappa.png", "https://example.com/wave.png"
LOOP = ["object.create", "object.keys", "logic.for_each", "object.get", "media.keep_locally", "object.set"]


class TestKeepEmotesUpgrade(unittest.IsolatedAsyncioTestCase):
    """Settings version 12, his 12-01: Keep media locally's emoji dictionary becomes a For each loop (Create object,
    Keep media locally per emote, Set in object)."""

    async def asyncSetUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.web = FakeMediaWeb()
        self.web.picture(KAPPA)
        self.web.picture(WAVE)
        self.actions = ActionRegistry()
        variables = VariableStore(folder / "variables")
        LogicActions(variables).add_to(self.actions)
        ObjectActions().add_to(self.actions)
        MediaActions(MediaBuffer(folder / "media", self.web.transport, resolve=self.web.resolve)).add_to(self.actions)
        self.runner = FlowRunner(self.actions, variables)
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"), self.runner,
                                 self.actions)
        self.flows.load()
        self.upgrade = KeepEmotesUpgrade(self.flows)

    async def asyncTearDown(self) -> None:
        self._dir.cleanup()

    async def _end(self, flow: Flow, **inputs) -> dict:
        results = await self.runner.run(flow, inputs=inputs)
        return next(r["result"] for r in results if r["action"] == "logic.end")

    async def test_a_dictionary_only_box_becomes_the_loop_and_gives_the_same(self) -> None:
        keep = FlowNode("n2", "media.keep_locally", {"emoji_dict": "${box.input.emotes}", "folder": "emotes",
                                                     "max_mb": 100, "file_mb": 5, "days": 30}, box=(5.0, 6.0))
        end = FlowNode("n3", "logic.end", {"emoji_dict": "${box.n2.emoji_dict}"})
        self.flows.save(Flow("f", "F", (keep, end), (FlowWire("start", "out", "n2"), FlowWire("n2", "done", "n3"))))
        self.assertEqual(["flow 'F': its emoji dictionary kept by a For each loop"], self.upgrade.run())
        flow = self.flows.get("f")
        self.assertEqual(LOOP + ["logic.end"], [node.action for node in flow.nodes])
        self.assertEqual("n2", flow.nodes[0].id)  # the wires into it stay
        each, get = flow.nodes[2].id, flow.nodes[3].id
        self.assertEqual({"url": f"${{box.{get}}}", "name": f"${{box.{each}.item}}", "folder": "emotes", "max_mb": 100,
                          "file_mb": 5, "days": 30}, flow.nodes[4].params)
        self.assertEqual("${box.n2}", flow.nodes[-1].params["emoji_dict"])
        self.assertIn(FlowWire(each, "done", "n3"), flow.wires)
        made = (await self._end(flow, emotes={"Kappa": KAPPA, "kitWave": WAVE}))["emoji_dict"]
        self.assertEqual(["Kappa", "kitWave"], list(made))
        self.assertRegex(made["Kappa"], r"^/toolbox/media/.*_Kappa\.png$")
        self.assertEqual([], self.upgrade.run())  # a second run changes nothing

    async def test_a_box_with_both_keeps_its_address_and_the_loop_comes_after_it(self) -> None:
        keep = FlowNode("n1", "media.keep_locally", {"url": KAPPA, "emoji_dict": "${box.input.emotes}"},
                        box=(10.0, 20.0))
        end = FlowNode("n2", "logic.end", {"picture": "${box.n1.address}", "emotes": "${box.n1.emoji_dict}"})
        self.flows.save(Flow("f", "F", (keep, end), (FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n2"))))
        self.upgrade.run()
        flow = self.flows.get("f")
        self.assertEqual(["media.keep_locally"] + LOOP + ["logic.end"], [node.action for node in flow.nodes])
        self.assertEqual({"url": KAPPA}, flow.nodes[0].params)
        create, each = flow.nodes[1].id, flow.nodes[3].id
        self.assertEqual({"picture": "${box.n1.address}", "emotes": f"${{box.{create}}}"}, flow.nodes[-1].params)
        self.assertTrue({FlowWire("n1", "done", create), FlowWire(each, "done", "n2")} <= set(flow.wires))
        given = await self._end(flow, emotes={"kitWave": WAVE})
        self.assertTrue(given["picture"].startswith("/toolbox/media/"))
        self.assertEqual(["kitWave"], list(given["emotes"]))

    async def test_a_keep_emotes_locally_box_becomes_the_loop_too(self) -> None:
        """The box this step made at first (only on his settings, 12-01)."""
        old = FlowNode("n1", "media.keep_emotes_locally", {"emoji_dict": "${box.input.emotes}", "folder": "x"})
        self.flows.save(Flow("f", "F", (old,), (FlowWire("start", "out", "n1"),)))
        self.upgrade.run()
        self.assertEqual(LOOP, [node.action for node in self.flows.get("f").nodes])

    async def test_a_flow_without_it_stays(self) -> None:
        self.flows.save(Flow("f", "F", (FlowNode("n1", "media.keep_locally", {"url": "x"}),)))
        self.assertEqual([], self.upgrade.run())


if __name__ == "__main__":
    unittest.main()
