import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.plugins.local_plugin_installer import LocalPluginInstaller
from streamer_toolbox.plugins.plugin_installer import PluginInstaller
from tests.plugins.test_plugin_installer import plugin_zip


def plugin_folder(folder: Path, plugin_id: str, version: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plugin.json").write_text(json.dumps({"id": plugin_id, "name": plugin_id.title(), "version": version,
                                                    "api_version": 9}), encoding="utf-8")
    (folder / "main.py").write_text(f"# {version}", encoding="utf-8")
    return folder


class TestLocalPluginInstaller(unittest.TestCase):
    """His wish of 12-26: "a local install for testing ... for offline plugins, too ... ask for replacing"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        base = Path(self._dir.name)
        self.plugins, self.work, self.mine = base / "plugins", base / "settings" / "cache" / "plugins", base / "work"
        self.local = LocalPluginInstaller(PluginInstaller(self.plugins, self.work), self.plugins, self.work)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def install(self, path: Path | str):
        return asyncio.run(self.local.install(path))

    def test_a_folder_is_copied_and_stays_where_it_is(self) -> None:
        source = plugin_folder(self.mine / "shelly", "shelly", "0.2.1")
        (source / "__pycache__").mkdir()
        (source / "__pycache__" / "main.cpython-314.pyc").write_bytes(b"x")
        self.assertEqual(("shelly", "0.2.1"), (self.local.look(f'"{source}"').id, self.local.look(source).version))
        self.assertEqual("0.2.1", self.install(source).version)
        self.assertEqual("# 0.2.1", (self.plugins / "shelly" / "main.py").read_text(encoding="utf-8"))
        self.assertFalse((self.plugins / "shelly" / "__pycache__").exists())
        self.assertTrue((source / "main.py").is_file())
        self.assertEqual(str(source), self.local.source("shelly"))
        self.assertEqual({"shelly": "0.2.1"}, self.local.installed())

    def test_the_same_id_is_replaced_and_the_old_one_kept(self) -> None:
        plugin_folder(self.plugins / "shelly", "shelly", "0.2.0")
        self.assertEqual("", self.local.source("shelly"))  # from a listing
        self.install(plugin_folder(self.mine / "shelly", "shelly", "0.2.1"))
        self.assertEqual({"shelly": "0.2.1"}, self.local.installed())
        self.assertEqual("# 0.2.0", (self.work / "kept" / "shelly-0.2.0" / "main.py").read_text(encoding="utf-8"))

    def test_a_folder_with_the_plugin_one_down_or_several(self) -> None:
        plugin_folder(self.mine / "repo" / "shelly", "shelly", "0.2.1")
        self.assertEqual("shelly", self.local.look(self.mine / "repo").id)
        plugin_folder(self.mine / "repo" / "zigbee2mqtt", "zigbee2mqtt", "0.2.0")
        with self.assertRaisesRegex(RuntimeError, r"several plugins \(shelly, zigbee2mqtt\)"):
            self.local.look(self.mine / "repo")

    def test_a_zip_for_offline(self) -> None:
        archive = self.mine / "jokes.zip"
        archive.parent.mkdir(parents=True)
        archive.write_bytes(plugin_zip("jokes", "1.0.0", top="jokes/"))
        self.assertEqual("1.0.0", self.local.look(archive).version)
        self.install(archive)
        self.assertEqual({"jokes": "1.0.0"}, self.local.installed())
        self.assertEqual(str(archive), self.local.source("jokes"))

    def test_what_isnt_a_plugin(self) -> None:
        self.mine.mkdir()
        (self.mine / "notes.txt").write_text("x", encoding="utf-8")
        for path, why in (("", "type or paste"), (self.mine / "nothing", "there is no folder"),
                          (self.mine / "notes.txt", "folder or its .zip"), (self.mine, "no plugin.json")):
            with self.assertRaisesRegex(RuntimeError, why):
                self.local.look(path)
        plugin_folder(self.plugins / "shelly", "shelly", "0.2.0")
        with self.assertRaisesRegex(RuntimeError, "plugins folder already"):
            self.local.look(self.plugins / "shelly")
        (self.mine / "bad").mkdir()
        (self.mine / "bad" / "plugin.json").write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "not valid JSON"):
            self.install(self.mine / "bad")
        self.assertEqual({"shelly": "0.2.0"}, self.local.installed())


if __name__ == "__main__":
    unittest.main()
