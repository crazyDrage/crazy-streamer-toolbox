import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.plugins.plugin_loader import PluginLoader
from streamer_toolbox.plugins.plugin_manifest import PluginManifest, version_tuple
from tests.fakes.fake_plugin_context import FakePluginContext
from tests.helpers.plugin_folder_builder import WORKING_PLUGIN, unique_id, write_plugin

FILES = {"main.py": WORKING_PLUGIN, "lib/helper.py": 'GREETING = "hi"'}


class TestPluginRequires(unittest.TestCase):
    """His 12-27: "If an plugin needs another plugin, we need to list that in the plugin information"."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.actions = ActionRegistry()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _loader(self) -> PluginLoader:
        return PluginLoader(self.root, lambda pid, folder: FakePluginContext(pid, self.actions, folder=folder),
                            lambda: [])

    def test_a_plugin_loads_after_the_one_it_needs(self) -> None:
        needs, base = "a" + unique_id(), "z" + unique_id()  # by name it would come first
        write_plugin(self.root, needs, FILES, requires=[base])
        write_plugin(self.root, base, FILES, version="0.3.0")
        loader = self._loader()
        loader.load_all()
        self.assertEqual([base, needs], loader.loaded)

    def test_a_missing_switched_off_or_old_plugin_stops_it(self) -> None:
        base = "z" + unique_id()
        write_plugin(self.root, base, FILES, version="0.2.9")
        gone, off, old = ("a" + unique_id() for _ in range(3))
        write_plugin(self.root, gone, FILES, requires=["nothing_here"])
        write_plugin(self.root, off, FILES, requires=[base])
        write_plugin(self.root, old, FILES, requires={base: "0.10.0"})
        loader = self._loader()
        loader.load_all({gone, off})
        self.assertEqual("needs the plugin nothing_here, which isn't installed", loader.failed[gone])
        self.assertEqual(f"needs the plugin {base}, which is switched off", loader.failed[off])
        loader = self._loader()
        loader.load_all()
        self.assertEqual(f"needs the plugin {base} 0.10.0 or newer (installed: 0.2.9)", loader.failed[old])
        self.assertIn(base, loader.loaded)

    def test_the_manifest_reads_both_shapes(self) -> None:
        folder = write_plugin(self.root, "x" + unique_id(), {}, requires={"one": "1.2", "two": ""})
        self.assertEqual((("one", "1.2"), ("two", "")), PluginManifest.read(folder / "plugin.json").requires)
        bad = write_plugin(self.root, "y" + unique_id(), {}, requires="one")
        with self.assertRaisesRegex(ValueError, "requires must name plugin ids"):
            PluginManifest.read(bad / "plugin.json")

    def test_versions_compare_as_numbers(self) -> None:
        self.assertLess(version_tuple("0.9.0"), version_tuple("0.10.0"))
        self.assertEqual((1, 2, 0), version_tuple("1.2.0-dev.1"))


if __name__ == "__main__":
    unittest.main()
