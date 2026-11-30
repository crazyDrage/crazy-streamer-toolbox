import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.exports.toolbox_export import ToolboxExport
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.templates.template_library import SHIPPED, TemplateLibrary
from tests.fakes.toolbox_settings import ToolboxSettings


class TestTemplateLibrary(unittest.TestCase):
    """His round 98: templates with a title, a description and an import button; shipped ones and his own."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.shipped = folder / "shipped"
        self.shipped.mkdir()
        self.library = TemplateLibrary(folder / "settings" / "templates", self.shipped)
        self.mine = ToolboxSettings(folder / "mine")
        self.mine.flows.save(Flow("scene", "obs scene - human", (FlowNode("n1", "sound.play"),)))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _export(self, title: str, description: str = "") -> ToolboxExport:
        export = self.mine.finder.export(title, self.mine.finder.connected([("flow", "scene")]))
        export.description = description
        return export

    def test_his_own_are_saved_listed_after_the_shipped_ones_and_can_be_deleted(self) -> None:
        (self.shipped / "zebra.toolbox").write_bytes(self._export("Zebra", "comes along").to_bytes())
        made = self.library.save(self._export("Scene switch", "Moves the scene"))
        again = self.library.save(self._export("Scene switch"))
        self.assertNotEqual(made.id, again.id)  # the first one stays
        listed = self.library.all()
        self.assertEqual([("Zebra", True), ("Scene switch", False), ("Scene switch", False)],
                         [(t.title, t.shipped) for t in listed])
        self.assertEqual(("Moves the scene", "1 flow"), (made.description, made.inside))
        self.assertEqual("Scene switch", self.library.export(made.id).title)
        self.library.delete(made.id)
        self.assertEqual(2, len(self.library.all()))
        with self.assertRaisesRegex(ValueError, "can't be deleted"):
            self.library.delete("zebra")

    def test_a_broken_file_is_left_out_and_odd_ids_are_refused(self) -> None:
        (self.shipped / "broken.toolbox").write_bytes(b"not a zip")
        self.assertEqual([], self.library.all())
        for bad in ("../secrets", "own:..", "own:a/b", "own:a\\b", "nothing"):
            with self.assertRaisesRegex(ValueError, "no template"):
                self.library.export(bad)

    def test_the_shipped_templates_are_all_readable(self) -> None:
        for path in SHIPPED.glob("*.toolbox"):
            with self.subTest(path.name):
                export = ToolboxExport.from_bytes(path.read_bytes())
                self.assertTrue(export.title and export.description, "a shipped one has a title and a description")


if __name__ == "__main__":
    unittest.main()
