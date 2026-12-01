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
from streamer_toolbox.core.upgrades.role_icon_upgrade import RoleIconUpgrade
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestRoleIconUpgrade(unittest.TestCase):
    """Settings version 10: the chat type that came with the toolbox gets role_icon, and Event: chat · Twitch as
    the toolbox made it (versions 6 to 9), unchanged, is made new with a role icon per role (his 11-30: "Update
    the default twitch events for it")."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.path = folder / "event_types.json"
        events = EventTypeStore(self.path)
        chat = events.get("chat")  # as version 9 had it: no role_icon
        events.save("chat", replace(chat, values=tuple(v for v in chat.values if v.name not in (
            "role_icon", "channel", "shared", "channel_icon"))))  # version 9 had none of them
        self.events = EventTypeStore(self.path)
        actions = ActionRegistry()
        variables = VariableStore(folder / "variables")
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"),
                                 FlowRunner(actions, variables), actions)
        self.flows.load()
        self.event_flows = EventFlows(self.flows, self.events, variables)
        self.upgrade = RoleIconUpgrade(
            lambda: self.events.add_values("chat", (EventValue("role_icon"),)),
            self.flows, lambda: self.event_flows.update_platform_flows("chat"))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _version_9(self) -> Flow:
        """Event: chat and Event: chat · Twitch as version 9 made them (the Twitch one switched off by him)."""
        self.event_flows.make(self.events.get("chat"))
        made = next(f for f in self.flows.all() if f.label == "Event: chat · Twitch")
        send = made.nodes[-1]
        self.assertNotIn("role_icon", send.params)  # the type has no role_icon yet
        twitch = replace(made, nodes=(made.nodes[0], send), enabled=False,
                         wires=(FlowWire("t1", "out", "n2"), FlowWire("n2", "done", "n1")))
        self.flows.save(twitch, made.name)
        return twitch

    def test_the_chat_type_gets_role_icon_once(self) -> None:
        self.assertEqual(["the chat event got the value role_icon"], self.upgrade.run())
        self.assertEqual("role_icon", EventTypeStore(self.path).get("chat").values[-1].name)
        self.assertEqual([], self.upgrade.run())

    def test_the_twitch_flow_as_made_is_made_new_keeping_its_name_and_on_off(self) -> None:
        old = self._version_9()
        main = next(f for f in self.flows.all() if f.label == "Event: chat")
        mine = replace(main, description="changed by him")
        self.flows.save(mine, main.name)
        said = self.upgrade.run()
        self.assertIn("flow 'Event: chat · Twitch': made new (a role icon per role)", said)
        new = self.flows.get(old.name)
        self.assertFalse(new.enabled)
        self.assertIn("logic.switch", [n.action for n in new.nodes])
        self.assertEqual("${box.n5}", new.nodes[-1].params["role_icon"])
        self.assertEqual("changed by him", self.flows.get(main.name).description)  # the main flow stays
        self.assertEqual([], self.upgrade.run())  # twice: nothing

    def test_a_twitch_flow_he_changed_stays(self) -> None:
        old = self._version_9()
        changed = [replace(old, nodes=(old.nodes[0], replace(old.nodes[1], params={
                       **old.nodes[1].params, "color": "#ff0000"}))),
                   replace(old, wires=(*old.wires, FlowWire("n2", "done", "n1", "set")))]
        for flow in changed:
            with self.subTest(flow=flow):
                self.flows.save(flow, old.name)
                self.upgrade.run()
                self.assertEqual(flow, self.flows.get(old.name))
