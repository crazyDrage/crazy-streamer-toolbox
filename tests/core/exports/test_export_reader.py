import json
import tempfile
import unittest
from pathlib import Path

import tomlkit

from streamer_toolbox.core.alerts.alert_item import AlertItem
from streamer_toolbox.core.alerts.alert_rule import AlertRule
from streamer_toolbox.core.exports.export_reader import ExportReader
from streamer_toolbox.core.exports.import_row import NEW
from streamer_toolbox.core.exports.toolbox_export import TEXT_LIMIT, ToolboxExport
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_pack import FlowPack
from streamer_toolbox.core.upgrades.build_object_upgrade import BuildObjectUpgrade
from tests.fakes.toolbox_settings import ToolboxSettings


class TestExportReader(unittest.TestCase):
    """His round 98: export and import as a file or as text for the clipboard (a chat), one JSON for all."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.mine = ToolboxSettings(folder / "mine")
        self.theirs = ToolboxSettings(folder / "theirs")
        picture = folder / "cheer.png"
        picture.write_bytes(bytes(range(256)))
        self.mine.events.add("cheer")
        self.mine.alerts.save(AlertRule("cheer", "Cheer", on=True,
                                          items=(AlertItem("picture", file=str(picture)),), event="cheer"))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _export(self) -> ToolboxExport:
        return self.mine.finder.export("Cheer", self.mine.finder.connected([("alert", "cheer")]))

    def test_the_text_is_one_line_of_json_with_the_versions_and_the_files(self) -> None:
        made = self._export()
        text = made.to_text()
        self.assertNotIn("\n", text)
        data = json.loads(text)
        self.assertEqual((made.settings_version, made.app_version), (data["settings_version"], data["app_version"]))
        back = ExportReader.text(text)
        self.assertEqual((made.title, made.entries, made.files), (back.title, back.entries, back.files))
        self.assertEqual(bytes(range(256)), next(iter(back.files.values())))
        self.assertLess(len(text), TEXT_LIMIT)

    def test_pasted_from_a_chat_with_fences_or_a_line_before_it(self) -> None:
        text = self._export().to_text()
        for pasted in (f"```json\n{text}\n```", f"here is my alert:\n{text}\n", f"  {text}  "):
            self.assertEqual("Cheer", ExportReader.text(pasted).title)

    def test_a_cut_off_or_wrong_text_says_why(self) -> None:
        text = self._export().to_text()
        with self.assertRaisesRegex(ValueError, "broken"):
            ExportReader.text(text[: len(text) // 2])
        with self.assertRaisesRegex(ValueError, "empty"):
            ExportReader.text("  ")
        with self.assertRaisesRegex(ValueError, "not a toolbox export"):
            ExportReader.text("hello there")
        with self.assertRaisesRegex(ValueError, "newer toolbox"):
            ExportReader.text(text.replace('"toolbox_export":1', '"toolbox_export":2'))

    def test_a_file_can_be_the_zip_the_json_or_an_old_flow_export(self) -> None:
        made = self._export()
        self.assertEqual(made.entries, ExportReader.file(made.to_bytes(), "Cheer.toolbox").entries)
        self.assertEqual(made.entries, ExportReader.file(made.to_text().encode(), "Cheer.json").entries)
        self.mine.flows.save(Flow("thanks", "Thanks", (FlowNode("n1", "sound.play"),), folder="Alerts"))
        old = ExportReader.file(self.mine.flows.export_text("thanks").encode(), "thanks.toml")
        self.assertEqual([("flow", "thanks", "Thanks")], [(e["kind"], e["key"], e["title"]) for e in old.entries])
        pack = ExportReader.file(self.mine.flows.folder_pack("Alerts").to_text().encode(), "Alerts.flows.toml")
        self.assertEqual(("Alerts", ["thanks"]), (pack.title, [e["key"] for e in pack.entries]))
        self.assertEqual([NEW], [row.state for row in self.theirs.importer.rows(pack)])

    def test_a_pasted_flow_from_settings_version_7_arrives_upgraded(self) -> None:
        # his 11-22: "Make sure the settings version and toolbox version is included. Just in case something needs
        # to be converted": Build object had name/value pairs before version 8
        old = {"label": "Old build", "settings_version": 7, "nodes": [
            {"id": "n1", "action": "object.build", "params": {"name_1": "x", "value_1": 5, "start": ""}}]}
        upgrade = BuildObjectUpgrade(self.theirs.flows)
        seen = []
        # as the toolbox does (toolbox_assembly: flows.upgrade = upgrades.flow), with only the version 8 step
        self.theirs.flows.upgrade = lambda flow, version: seen.append(version) or (
            upgrade.flow(flow) if version < upgrade.version else flow)
        export = ExportReader.text(tomlkit.dumps(old), "old_build.toml")
        self.assertEqual(7, export.settings_version)
        self.theirs.importer.run(ToolboxExport.from_text(export.to_text()))
        self.assertEqual({"x": 5}, self.theirs.flows.get("old_build").nodes[0].params)
        self.assertEqual([7], seen)

    def test_a_pack_keeps_its_settings_version(self) -> None:
        pack = FlowPack("F", (Flow("a", "A", (FlowNode("n1", "sound.play"),)),), settings_version=3)
        self.assertEqual(3, ExportReader.text(pack.to_text()).settings_version)


if __name__ == "__main__":
    unittest.main()
