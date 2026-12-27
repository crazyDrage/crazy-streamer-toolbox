import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.alerts.alert_input import AlertInput
from streamer_toolbox.core.alerts.alert_item import AlertItem
from streamer_toolbox.core.alerts.alert_rule import AlertRule
from streamer_toolbox.core.event_types.event_value import EventValue
from streamer_toolbox.core.exports.toolbox_export import ToolboxExport
from streamer_toolbox.core.widgets.widget import Widget
from tests.fakes.toolbox_settings import ToolboxSettings


class TestReplaceSettings(unittest.TestCase):
    """His round 98: an edit page's Import asks "normal import, or the settings should be replaced"; replaced,
    the open one takes the export's settings and keeps its name and connections."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.theirs = ToolboxSettings(folder / "theirs")
        self.mine = ToolboxSettings(folder / "mine")
        picture = folder / "party.gif"
        picture.write_bytes(b"gif")
        self.theirs.events.add("cheer")
        self.theirs.alerts.save(AlertRule("cheer", "Their cheer",
                                            items=(AlertItem("text", text="{user} cheers!"),
                                                   AlertItem("picture", file=str(picture))),
                                          seconds=9, event="cheer", on=False,
                                          inputs=(AlertInput("viewer", "text", "Fox"),)))
        self.mine.events.add("bits")
        self.mine.alerts.save(AlertRule("mine", "My bits", items=(AlertItem("text", text="old"),), seconds=3,
                                          event="bits", on=True))
        self.mine_inputs = self.mine.alerts.get("mine").inputs
        self.assertNotIn("viewer", [i.name for i in self.mine_inputs])

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _copied(self, kind: str, key: str) -> ToolboxExport:
        parts = self.theirs.finder.connected([(kind, key)])
        return ToolboxExport.from_text(self.theirs.finder.export("Theirs", parts).to_text())

    def test_an_alert_takes_the_look_and_keeps_its_name_event_and_switch(self) -> None:
        before = sorted(r.id for r in self.mine.alerts.all())
        said = self.mine.importer.replace_settings(self._copied("alert", "cheer"), "alert", "mine")
        rule = self.mine.alerts.get("mine")
        self.assertEqual(("My bits", "bits", True), (rule.name, rule.event, rule.on))
        self.assertEqual(self.mine_inputs, rule.inputs)  # its event's values, not those of the other event
        self.assertEqual(("{user} cheers!", 9), (rule.text, rule.seconds))
        self.assertEqual(b"gif", Path(rule.items[-1].file).read_bytes())  # its picture came along, into media/
        self.assertIn("Their cheer", said)
        self.assertEqual(before, sorted(r.id for r in self.mine.alerts.all()))  # nothing else came in

    def test_a_widget_takes_the_files_and_keeps_its_events(self) -> None:
        self.theirs.widgets.save(Widget("bar", js="// theirs", events=("cheer",)))
        self.mine.widgets.save(Widget("goal", js="// mine", events=("bits",)))
        self.mine.importer.replace_settings(self._copied("widget", "bar"), "widget", "goal")
        goal = self.mine.widgets.get("goal")
        self.assertEqual(("// theirs", ("bits",)), (goal.js, goal.events))

    def test_an_event_takes_the_values_and_keeps_its_name(self) -> None:
        self.theirs.events.add("cheer", (EventValue("user", "Fox"), EventValue("bits", "100")))
        self.theirs.events.save("cheer", self.theirs.events.get("cheer"))
        export = self._copied("event", "cheer")
        self.mine.importer.replace_settings(export, "event", "bits")
        bits = self.mine.events.get("bits")
        self.assertEqual("bits", bits.name)
        self.assertEqual(self.theirs.events.get("cheer").values, bits.values)

    def test_nothing_of_that_kind_or_a_newer_export_is_refused(self) -> None:
        export = self._copied("alert", "cheer")
        with self.assertRaisesRegex(ValueError, "no widget"):
            self.mine.importer.replace_settings(export, "widget", "goal")
        export.settings_version = 999
        with self.assertRaisesRegex(ValueError, "newer toolbox"):
            self.mine.importer.replace_settings(export, "alert", "mine")


if __name__ == "__main__":
    unittest.main()
