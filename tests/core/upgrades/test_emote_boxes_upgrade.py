import tempfile
import unittest
from pathlib import Path

import httpx

from streamer_toolbox.connections.twitch.boxes.bttv_emote_list import BttvEmoteList
from streamer_toolbox.connections.twitch.boxes.bttv_emotes import BttvEmotes
from streamer_toolbox.connections.twitch.boxes.twitch_emotes import EMOTE_PICTURE, TwitchEmotes
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.cache.remembered_actions import RememberedActions
from streamer_toolbox.core.cache.remembered_values import RememberedValues
from streamer_toolbox.core.data.object_actions import ObjectActions
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_input import FlowInput
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.media.media_actions import MediaActions
from streamer_toolbox.core.media.media_buffer import MediaBuffer
from streamer_toolbox.core.upgrades.emote_boxes_upgrade import NEEDS_LIST, EmoteBoxesUpgrade
from streamer_toolbox.core.upgrades.keep_emotes_upgrade import KeepEmotesUpgrade
from streamer_toolbox.core.variables.variable_store import VariableStore
from streamer_toolbox.core.widgets.emote_lookup import EmoteLookup
from tests.fakes.fake_media_web import FakeMediaWeb

KAPPA = EMOTE_PICTURE.format(id="25", theme="dark")
LURK = "https://cdn.betterttv.net/emote/b1/3x"
BTTV = {"/3/cached/emotes/global": [],
        "/3/cached/users/twitch/42": {"channelEmotes": [{"id": "b1", "code": "crazyLurk"}], "sharedEmotes": []}}


def old_flow() -> Flow:
    """The emote part of "Twitch pfp and chat emotes" as v0.5.x made it."""
    nodes = (FlowNode("n6", "twitch.emotes", {"emotes": "${box.input.emotes}", "folder": "twitch_emotes"},
                      box=(1520.0, 40.0)),
             FlowNode("n8", "twitch.bttv_emotes", {"message": "${box.input.message}", "folder": "bttv_emotes"},
                      box=(1820.0, 40.0)),
             FlowNode("n9", "object.join", {"first": "${box.n8.emoji_dict}", "second": "${box.n6.emoji_dict}"},
                      box=(1820.0, 300.0)),
             FlowNode("n7", "logic.end", {"emoji_dict": "${box.n9}"}, box=(2120.0, 40.0)))
    wires = (FlowWire("start", "out", "n6"), FlowWire("n6", "done", "n8"), FlowWire("n8", "done", "n7"))
    return Flow("f", "F", nodes, wires, inputs=(FlowInput("emotes", ""), FlowInput("message", "")))


class TestEmoteBoxesUpgrade(unittest.IsolatedAsyncioTestCase):
    """Settings version 9, his 11-14 "the keep media localy should be a seperate box" and 11-23 "We shoudl seperate
    the chache for twitch and BetterTTV emotes"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.web = FakeMediaWeb()
        self.web.picture(KAPPA)
        self.web.picture(LURK)
        self.buffer = MediaBuffer(folder / "media", self.web.transport, resolve=self.web.resolve)
        self.asked: list[str] = []
        self.actions = ActionRegistry()
        variables = VariableStore(folder / "variables")
        LogicActions(variables).add_to(self.actions)
        RememberedActions(RememberedValues(folder / "remembered.json")).add_to(self.actions)
        MediaActions(self.buffer).add_to(self.actions)
        ObjectActions().add_to(self.actions)
        self.actions.add_box(TwitchEmotes(), "twitch")
        self.actions.add_box(BttvEmotes(), "twitch")
        self.actions.add_box(BttvEmoteList(EmoteLookup(httpx.MockTransport(self._bttv)), lambda: "42"), "twitch")
        self.runner = FlowRunner(self.actions, variables)
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"), self.runner,
                                 self.actions)
        self.flows.load()
        self.upgrade = EmoteBoxesUpgrade(self.flows)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _bttv(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request.url.path)
        return httpx.Response(200, json=BTTV[request.url.path])

    async def _emojis(self, flow: Flow, message: str = "hi crazyLurk Kappa") -> dict:
        results = await self.runner.run(flow, inputs={"emotes": [{"name": "Kappa", "id": "25"}], "message": message})
        return next(r["result"] for r in results if r["action"] == "logic.end")["emoji_dict"]

    async def test_the_old_flow_gives_the_same_emotes_each_in_its_own_folder(self) -> None:
        self.flows.save(old_flow())
        self.assertEqual(["flow 'F': emotes kept by a Keep media locally box"], self.upgrade.run())
        flow = self.flows.get("f")
        keeps = {n.params["folder"]: n for n in flow.nodes if n.action == "media.keep_locally"}
        self.assertEqual({"twitch_emotes", "bttv_emotes"}, set(keeps))
        self.assertEqual("${box.n6.emoji_dict}", keeps["twitch_emotes"].params["emoji_dict"])
        self.assertEqual("${box.n8.emoji_dict}", keeps["bttv_emotes"].params["emoji_dict"])
        self.assertEqual((100, 5, 30), tuple(keeps["bttv_emotes"].params[k] for k in ("max_mb", "file_mb", "days")))
        flow = KeepEmotesUpgrade(self.flows).flow(flow)  # then version 12: a For each loop keeps each emote
        keeps = {n.params["folder"]: n for n in flow.nodes if n.action == "media.keep_locally"}
        emojis = await self._emojis(flow)
        self.assertEqual({"Kappa", "crazyLurk"}, set(emojis))
        for word, keep in (("Kappa", keeps["twitch_emotes"]), ("crazyLurk", keeps["bttv_emotes"])):
            self.assertIn(f"/group/{keep.params['folder']}/", emojis[word])
            self.assertIsNotNone(self.buffer.find_shared(keep.params["folder"], emojis[word].rsplit("/", 1)[1]))

    async def test_bettertv_is_asked_once_for_many_messages(self) -> None:
        self.flows.save(old_flow())
        self.upgrade.run()
        flow = self.flows.get("f")
        flow = KeepEmotesUpgrade(self.flows).flow(flow)  # then version 12: a For each loop keeps each emote
        await self._emojis(flow)
        await self._emojis(flow, "crazyLurk again")
        self.assertEqual(2, len(self.asked))  # the global list and the channel's, once

    def test_a_second_run_changes_nothing(self) -> None:
        self.flows.save(old_flow())
        self.upgrade.run()
        once = self.flows.get("f")
        self.assertEqual([], self.upgrade.run())
        self.assertEqual(once, self.flows.get("f"))

    def test_keep_off_gets_no_keep_box_and_a_channel_stays(self) -> None:
        node = FlowNode("n1", "twitch.bttv_emotes", {"message": "x", "channel": "7", "keep": False, "folder": "a"})
        changed = self.upgrade.flow(Flow("f", "F", (node,), (FlowWire("start", "out", "n1"),)))
        self.assertEqual({"cache.value", "twitch.bttv_emote_list", "twitch.bttv_emotes"},
                         {n.action for n in changed.nodes})
        by_action = {n.action: n for n in changed.nodes}
        self.assertEqual("7", by_action["cache.value"].params["key"])
        self.assertEqual({"channel": "7"}, by_action["twitch.bttv_emote_list"].params)
        self.assertNotIn("keep", by_action["twitch.bttv_emotes"].params)

    def test_a_box_no_wire_reaches_gets_a_note_instead_of_a_chain(self) -> None:
        changed = self.upgrade.flow(Flow("f", "F", (FlowNode("n1", "twitch.bttv_emotes", {"message": "x", "keep": False}),)))
        self.assertEqual(1, len(changed.nodes))
        self.assertEqual(NEEDS_LIST, changed.nodes[0].note)

    def test_its_variable_is_saved_by_the_keep_box(self) -> None:
        node = FlowNode("n1", "twitch.emotes", {"emotes": "x"}, save_as="emoji")
        changed = self.upgrade.flow(Flow("f", "F", (node,), (FlowWire("start", "out", "n1"),)))
        by_action = {n.action: n for n in changed.nodes}
        self.assertEqual(("", "emoji"), (by_action["twitch.emotes"].save_as, by_action["media.keep_locally"].save_as))


if __name__ == "__main__":
    unittest.main()
