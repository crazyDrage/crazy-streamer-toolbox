import json
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.alerts.alert_input import AlertInput
from streamer_toolbox.core.alerts.alert_item import AlertItem
from streamer_toolbox.core.alerts.alert_rule import AlertRule
from streamer_toolbox.core.alerts.alert_store import AlertStore
from streamer_toolbox.core.event_types.event_type_store import EventTypeStore
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_trigger import FlowTrigger
from streamer_toolbox.core.upgrades.donation_upgrade import DonationUpgrade
from streamer_toolbox.core.variables.variable_store import VariableStore
from streamer_toolbox.core.widgets.widget import Widget
from streamer_toolbox.core.widgets.widget_store import WidgetStore

OLD_CHEER_TYPE = {"name": "cheer", "values": [
    {"name": "user", "default": "", "kind": "text", "also_known_as": ["name"]},
    {"name": "bits", "default": "100", "kind": "number", "also_known_as": ["amount"]},
    {"name": "message", "default": "", "kind": "text", "also_known_as": ["message"]},
    {"name": "platform", "default": "", "kind": "text"}], "also_known_as": ["cheer-latest"], "default": True}


class TestDonationUpgrade(unittest.TestCase):
    """Settings version 15, his 12-27: the Any platform cheer is donation (amount, currency)."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        actions = ActionRegistry()
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"),
                                 FlowRunner(actions, VariableStore(folder / "variables")), actions)
        self.flows.load()
        self.alerts = AlertStore(folder / "alerts.json")
        self.widgets = WidgetStore(folder / "widgets")
        # an event_types.json of version 14: cheer shown, from before donation existed
        (folder / "event_types.json").write_text(json.dumps({
            "types": [OLD_CHEER_TYPE | {"hidden": False}],
            "defaults_added": ["chat", "chat_deleted", "follow", "sub", "resub", "gift", "cheer", "raid", "tip",
                               "redeem", "community_gift", "superchat", "member", "charity", "merch"],
            "flows_made": ["cheer"]}), encoding="utf-8")
        self.events = EventTypeStore(folder / "event_types.json")
        self.upgrade = DonationUpgrade(self.flows, self.alerts, self.widgets,
                                       lambda: self.events.replace_default("cheer", "donation"),
                                       lambda: self.events.add_other_names("sub", ("sponsor-latest",)))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _old_settings(self) -> None:
        self.flows.save(Flow("event_cheer", "Event: cheer", (
            FlowNode("n7", "var.set", {"name": "event_cheer_platforms_with_own_flow", "value": "[]"}),
            FlowNode("n1", "event.send.cheer", {"user": "${box.t1.user}", "bits": "${box.t1.bits}",
                                                "message": "${box.t1.message}"})),
            triggers=(FlowTrigger("cheer", {}, "t1"),),
            description="Sends the event 'cheer' (Overlay → Events) on every cheer"))
        self.flows.save(Flow("thanks", "Thanks", (FlowNode("n1", "text.build", {"text": "${box.t1.bits}"}),),
                             triggers=(FlowTrigger("twitch.cheer", {}, "t1"),)))  # Twitch's own: stays
        self.alerts.save(AlertRule("cheer", "Cheer", (AlertInput("user", "text", "Kit", False),
                                                      AlertInput("bits", "number", "100", True)),
                                   items=(AlertItem("text", text="{user} cheered {amount} bits!"),), event="cheer"))
        self.widgets.save(Widget("bar", js="//", events=("cheer", "follow")))

    def test_the_old_cheer_becomes_donation_everywhere(self) -> None:
        self._old_settings()
        said = self.upgrade.run()
        self.assertIn("Overlay → Events: cheer is donation", said)
        flow = self.flows.get("event_cheer")
        nodes = {node.id: node for node in flow.nodes}
        self.assertEqual(("Event: donation", "donation"), (flow.label, flow.triggers[0].kind))
        self.assertEqual(("event.send.donation", {"user": "${box.t1.user}", "amount": "${box.t1.amount}",
                                                  "currency": "${box.t1.currency}", "message": "${box.t1.message}"}),
                         (nodes["n1"].action, nodes["n1"].params))
        self.assertEqual("event_donation_platforms_with_own_flow", nodes["n7"].params["name"])
        self.assertIn("'donation'", flow.description)
        self.assertEqual("${box.t1.bits}", self.flows.get("thanks").nodes[0].params["text"])
        rule = self.alerts.get("cheer")
        self.assertEqual(("donation", "Donation", ["user", "amount", "currency"], "{user} donated {amount} {currency}!"),
                         (rule.event, rule.name, [i.name for i in rule.inputs], rule.items[0].text))
        self.assertEqual(("donation", "follow"), self.widgets.get("bar").events)
        kind = self.events.get("donation")
        self.assertIsNone(self.events.get("cheer"))
        self.assertEqual((False, ["user", "amount", "currency", "message", "platform"]),
                         (kind.hidden, [v.name for v in kind.values]))
        self.assertTrue(self.events.flow_made("donation"))

    def test_twice_changes_nothing(self) -> None:
        self._old_settings()
        self.upgrade.run()
        self.assertEqual([], self.upgrade.run())

    def test_a_send_box_with_a_typed_amount_gets_bits_as_its_currency(self) -> None:
        flow = self.upgrade.flow(Flow("f", "F", (FlowNode("n1", "event.send.cheer", {"bits": "500"}),)))
        self.assertEqual({"amount": "500", "currency": "bits"}, flow.nodes[0].params)


if __name__ == "__main__":
    unittest.main()
