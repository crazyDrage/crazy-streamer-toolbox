import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.event_types.event_flows import EventFlows
from streamer_toolbox.core.event_types.event_type_store import EventTypeStore
from streamer_toolbox.core.event_types.event_value import EventValue
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.upgrades.shared_chat_upgrade import SharedChatUpgrade
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestSharedChatUpgrade(unittest.TestCase):
    """Settings version 11 (his 12-01, shared chat): the chat type gets channel and shared; Event: chat · Twitch,
    changed by him or not, hears the shared chat and sends both; every other flow stays."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.path = folder / "event_types.json"
        events = EventTypeStore(self.path)
        chat = events.get("chat")  # as version 10 had it
        events.save("chat", replace(chat, values=tuple(v for v in chat.values
                                                       if v.name not in ("channel", "shared", "channel_icon"))))
        self.events = EventTypeStore(self.path)
        actions = ActionRegistry()
        variables = VariableStore(folder / "variables")
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"),
                                 FlowRunner(actions, variables), actions)
        self.flows.load()
        self.event_flows = EventFlows(self.flows, self.events, variables)
        self.upgrade = SharedChatUpgrade(lambda: self.events.add_values(
            "chat", (EventValue("channel"), EventValue("shared", "false", "yes_no"), EventValue("channel_icon"))),
            self.flows)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _version_10(self) -> tuple[Flow, Flow]:
        """Event: chat and Event: chat · Twitch as version 10 made them (role icons into Send chat), the Twitch one
        changed by him."""
        self.event_flows.make(self.events.get("chat"))
        twitch = next(f for f in self.flows.all() if f.label == "Event: chat · Twitch")
        send = twitch.nodes[-1]
        old = replace(twitch, triggers=(replace(twitch.triggers[0], match={}),), enabled=False,
                      nodes=(*(n for n in twitch.nodes[:-1] if n.id not in ("n12", "n13", "n14", "n16", "n17")),
                             replace(send, params={k: v for k, v in {**send.params, "color": "#ff0000"}.items()
                                                   if k not in ("channel", "shared", "channel_icon")})),
                      wires=tuple(w for w in twitch.wires if "n12" not in (w.source, w.target)
                                  and "n13" not in (w.source, w.target) and "n14" not in (w.source, w.target))
                      + (FlowWire("n5", "done", "n1"),))
        self.flows.save(old, twitch.name)
        return next(f for f in self.flows.all() if f.label == "Event: chat"), old

    def test_the_chat_type_gets_channel_and_shared_once(self) -> None:
        self.assertEqual(["the chat event got the value channel", "the chat event got the value shared",
                          "the chat event got the value channel_icon"], self.upgrade.run())
        shared = EventTypeStore(self.path).get("chat").values[-2]
        self.assertEqual(("shared", "false", "yes_no"), (shared.name, shared.default, shared.kind))
        self.assertEqual([], self.upgrade.run())

    def test_the_twitch_flow_gets_the_new_parts_and_keeps_his_changes(self) -> None:
        main, old = self._version_10()
        said = self.upgrade.run()
        self.assertIn("flow 'Event: chat · Twitch': hears the shared chat too, sends channel and shared and the "
                      "channel's icon", said)
        new = self.flows.get(old.name)
        self.assertEqual({"shared": "*"}, new.triggers[0].match)
        params = next(n for n in new.nodes if n.action == "event.send.chat").params
        self.assertEqual(("${box.t1.channel}", "${box.t1.shared}", "#ff0000"),
                         (params["channel"], params["shared"], params["color"]))
        self.assertFalse(new.enabled)
        self.assertEqual(main, self.flows.get(main.name))  # the main flow stays
        # his later 12-01: before Send chat, If shared → the helper for the channel → Choose → channel_icon
        by_id = {node.id: node for node in new.nodes}
        check, picture, pick = (by_id[box] for box in ("n12", "n13", "n14"))  # after his highest, n11
        self.assertEqual(("logic.if", "${box.t1.shared}"), (check.action, check.params["left"]))
        self.assertEqual("${box.t1.channel_id}", picture.params["user_id"])
        self.assertTrue(picture.action.startswith("flow."))
        self.assertEqual("${box.n14}", params["channel_icon"])
        self.assertIn(FlowWire("n5", "done", "n12"), new.wires)
        self.assertNotIn(FlowWire("n5", "done", "n1"), new.wires)
        self.assertIn(FlowWire("n14", "done", "n1"), new.wires)
        self.assertIn(FlowWire("n12", "else", "n14", "value_1"), new.wires)
        self.assertEqual([], self.upgrade.run())  # twice: nothing

    def test_a_shared_choice_he_made_and_his_own_values_stay(self) -> None:
        _, old = self._version_10()
        his = replace(old, triggers=(replace(old.triggers[0], match={"shared": "true"}),),
                      nodes=(*old.nodes[:-1], replace(old.nodes[-1], params={**old.nodes[-1].params,
                                                                              "channel": "somewhere"})))
        self.flows.save(his, old.name)
        self.upgrade.run()
        new = self.flows.get(old.name)
        self.assertEqual({"shared": "true"}, new.triggers[0].match)
        self.assertEqual("somewhere", next(n for n in new.nodes if n.action == "event.send.chat").params["channel"])

    def test_an_older_export_gets_the_same(self) -> None:
        _, old = self._version_10()
        self.assertEqual({"shared": "*"}, self.upgrade.flow(old).triggers[0].match)
        other = replace(old, label="My chat")
        self.assertEqual(other, self.upgrade.flow(other))


if __name__ == "__main__":
    unittest.main()
