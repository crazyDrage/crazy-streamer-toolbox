import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.alerts.alert_item import AlertItem
from streamer_toolbox.core.alerts.alert_rule import AlertRule
from streamer_toolbox.core.deck.deck import Deck
from streamer_toolbox.core.deck.deck_button import DeckButton
from streamer_toolbox.core.deck.deck_page import DeckPage
from streamer_toolbox.core.exports.import_row import BOTH, NEW, REPLACE, SAME, SKIP, TAKEN
from streamer_toolbox.core.exports.toolbox_export import ToolboxExport
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_trigger import FlowTrigger
from streamer_toolbox.core.widgets.widget import Widget
from tests.fakes.toolbox_settings import ToolboxSettings


class TestExportImporter(unittest.TestCase):
    """His round 86: an export from one toolbox into another; a taken name is his choice."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.mine = ToolboxSettings(folder / "mine")
        self.theirs = ToolboxSettings(folder / "theirs")
        for rule in self.theirs.alerts.all():  # the alerts a new toolbox starts with
            self.theirs.alerts.delete(rule.id)
        picture = folder / "donation.png"
        picture.write_bytes(b"png")
        self.picture = str(picture)
        self.mine.events.add("donation")
        self.mine.alerts.save(AlertRule("donation", "Donation", on=True,
                                          items=(AlertItem("picture", file=self.picture),), event="donation"))
        self.mine.flows.save(Flow("thanks", "Thanks", (FlowNode("n1", "sound.play"),)))
        self.mine.flows.save(Flow("event_donation", "Event: donation", (
            FlowNode("n1", "event.send.donation", {"only_to": "alert donation"}), FlowNode("n2", "flow.thanks")),
            triggers=(FlowTrigger("donation", {}, "t1"),)))
        self.mine.widgets.save(Widget("bar", js="// donation", events=("donation",)))
        self.mine.deck.save(Deck([DeckPage("Main", [DeckButton("Test donation", "flow.event_donation")])]))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _export(self) -> ToolboxExport:
        parts = self.mine.finder.connected([("alert", "donation")], ticked={("widget", "bar"), ("button", "Main/0")})
        return ToolboxExport.from_bytes(self.mine.finder.export("Donation set", parts).to_bytes())

    def test_into_an_empty_toolbox_everything_is_new_and_comes_in(self) -> None:
        export = self._export()
        states = {row.id: row.state for row in self.theirs.importer.rows(export)}
        self.assertEqual(SAME, states.pop(("event", "donation")))  # a default event: every toolbox has it
        self.assertEqual({NEW}, set(states.values()))
        self.theirs.importer.run(export)
        rule = self.theirs.alerts.get("donation")
        self.assertEqual(b"png", Path(rule.items[-1].file).read_bytes())
        # in the settings folder: portable (the real folders compared: Windows may write one short, RUNNER~1)
        self.assertTrue(Path(rule.items[-1].file).resolve().is_relative_to((self.theirs.folder / "media").resolve()))
        self.assertEqual("Event: donation", self.theirs.flows.get("event_donation").label)
        self.assertEqual(("donation",), self.theirs.widgets.get("bar").events)
        self.assertIsNotNone(self.theirs.events.get("donation"))
        self.assertEqual("flow.event_donation", self.theirs.deck.load().page("Main").buttons[0].action)

    def test_a_variables_group_comes_along(self) -> None:
        """His 12-07: variable groups everywhere a variable goes; an export carries the group."""
        self.mine.variables.set("state_kit", {"x": 1})
        self.mine.variables.groups.put("state_kit", "model states")
        parts = self.mine.finder.connected([("variable", "state_kit")])
        export = ToolboxExport.from_bytes(self.mine.finder.export("States", parts).to_bytes())
        self.theirs.importer.run(export)
        self.assertEqual(({"x": 1}, "model states"), (self.theirs.variables.get("state_kit"),
                                                      self.theirs.variables.groups.of("state_kit")))

    def test_the_same_toolbox_again_has_nothing_to_do(self) -> None:
        rows = self.mine.importer.rows(self._export())
        self.assertEqual({SAME}, {row.state for row in rows})

    def test_keep_both_renames_and_keeps_the_links(self) -> None:
        export = self._export()
        self.mine.flows.save(Flow("thanks", "Thanks", (FlowNode("n1", "sound.play", {"file": "other"}),)))
        self.mine.alerts.save(AlertRule("donation", "Donation", items=(AlertItem("text", text="mine"),), event="donation"))
        rows = {row.id: row for row in self.mine.importer.rows(export)}
        self.assertEqual((TAKEN, BOTH), (rows[("flow", "thanks")].state, rows[("flow", "thanks")].choice))
        self.mine.importer.run(export, {("alert", "donation"): BOTH})
        new = self.mine.flows.get("event_donation")  # the same as before: nothing to do
        self.assertEqual("flow.thanks", new.nodes[1].action)
        kept = self.mine.flows.get("thanks_2")
        self.assertEqual(("Thanks (imported)", False), (kept.label, kept.triggers_enabled))
        alert = self.mine.alerts.get("donation_2")
        self.assertEqual(("Donation (imported)", False), (alert.name, alert.on))  # nothing plays twice
        self.assertEqual("mine", self.mine.alerts.get("donation").text)

    def test_a_kept_both_flow_is_run_by_the_new_name_in_the_other_imported_flows(self) -> None:
        export = self._export()
        self.theirs.flows.save(Flow("thanks", "Theirs", ()))
        self.theirs.importer.run(export)
        self.assertEqual("flow.thanks_2", self.theirs.flows.get("event_donation").nodes[1].action)
        self.assertEqual("Theirs", self.theirs.flows.get("thanks").label)

    def test_replace_and_skip(self) -> None:
        export = self._export()
        self.theirs.alerts.save(AlertRule("donation", "Old"))
        self.theirs.flows.save(Flow("thanks", "Theirs", ()))
        self.theirs.importer.run(export, {("alert", "donation"): REPLACE, ("flow", "thanks"): SKIP})
        self.assertEqual("Donation", self.theirs.alerts.get("donation").name)
        self.assertEqual("Theirs", self.theirs.flows.get("thanks").label)

    def test_needs_lists_what_cant_come_along(self) -> None:
        self.mine.flows.save(Flow("thanks", "Thanks", (FlowNode("n1", "plugin.lamp"),),
                                  triggers=(FlowTrigger("redeem", {"reward": "Hydrate"}, "t1"),)))
        needs = self.theirs.importer.needs(self._export())
        self.assertIn("The box plugin.lamp (a plugin or a connection this toolbox doesn't have)", needs)
        self.assertIn('The Twitch reward "Hydrate" (made on Twitch, it can\'t come along)', needs)

    def test_an_export_from_a_newer_toolbox_is_refused(self) -> None:
        export = self._export()
        export.settings_version = 999
        with self.assertRaisesRegex(ValueError, "newer toolbox"):
            self.theirs.importer.rows(export)


if __name__ == "__main__":
    unittest.main()
