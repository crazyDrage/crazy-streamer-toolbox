import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from streamer_toolbox.core.system.toolbox_update import READY, RESULT
from streamer_toolbox.core.system.update_starter import UpdateStarter


class TestUpdateStarter(unittest.TestCase):
    """In the launcher: the swap runs with the new toolbox's Python, so the old one can be replaced."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        base = Path(self._dir.name)
        self.folder, self.root, self.new = base / "update", base / "toolbox", base / "update" / "0.3.0" / "t"
        self.python = self.new / "python" / ("python.exe" if sys.platform == "win32" else "bin/python3")
        self.python.parent.mkdir(parents=True)
        self.python.write_bytes(b"")
        self.started: list[tuple[list[str], dict]] = []

    def tearDown(self) -> None:
        self._dir.cleanup()

    def starter(self) -> UpdateStarter:
        return UpdateStarter(self.folder, self.root, ["toolbox", "--open", "window"],
                             lambda command, **options: self.started.append((command, options)))

    def test_the_swap_is_started_with_the_new_python(self) -> None:
        (self.folder / READY).write_text(json.dumps({"version": "0.3.0", "new": str(self.new)}), encoding="utf-8")
        self.assertTrue(self.starter().start())
        command, options = self.started[0]
        self.assertEqual(command[:3], [str(self.python), "-m", "streamer_toolbox.core.system.update_swap"])
        self.assertEqual(command[command.index("--"):], ["--", "toolbox", "--open", "window"])
        self.assertEqual((options["cwd"], options["env"]["PYTHONPATH"]), (self.new, str(self.new / "src")))
        self.assertFalse((self.folder / READY).exists())

    def test_going_back_puts_the_settings_copy_back_first(self) -> None:
        """His 12-11: the older version with the settings from before the update, put back while it is stopped."""
        settings = Path(self._dir.name) / "settings"
        (settings / "flows").mkdir(parents=True)
        (settings / "toolbox.toml").write_text("now", encoding="utf-8")
        copy = settings / "backups" / "before-0.7.0-2026-12-13_01-20-05.zip"
        copy.parent.mkdir()
        with zipfile.ZipFile(copy, "w") as packed:
            packed.writestr("toolbox.toml", "then")
        (self.folder / READY).write_text(json.dumps({"version": "0.6.2", "new": str(self.new), "restore": str(copy)}),
                                         encoding="utf-8")
        starter = UpdateStarter(self.folder, self.root, ["toolbox"], lambda command, **o: self.started.append((command, o)),
                                settings=settings)
        self.assertTrue(starter.start())
        self.assertEqual("then", (settings / "toolbox.toml").read_text(encoding="utf-8"))
        self.assertEqual(1, len(self.started))
        # a copy that can't be put back: no swap, this version starts again and says why
        copy.write_bytes(b"not a zip")
        (self.folder / READY).write_text(json.dumps({"version": "0.6.2", "new": str(self.new), "restore": str(copy)}),
                                         encoding="utf-8")
        self.assertFalse(starter.start())
        self.assertEqual(1, len(self.started))
        result = json.loads((self.folder / RESULT).read_text(encoding="utf-8"))
        self.assertFalse(result["ok"])
        self.assertIn("couldn't be put back", result["error"])

    def test_without_an_update_ready_the_old_toolbox_starts_again(self) -> None:
        self.assertFalse(self.starter().start())
        (self.folder / READY).write_text(json.dumps({"version": "0.3.0", "new": str(self.root)}), encoding="utf-8")
        self.assertFalse(self.starter().start())  # no Python in it
        self.assertEqual(self.started, [])


if __name__ == "__main__":
    unittest.main()
