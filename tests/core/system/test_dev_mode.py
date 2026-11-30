import tempfile
import tomllib
import unittest
from pathlib import Path

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.system.dev_mode import TABLE, WORD, DevMode


class TestDevMode(unittest.TestCase):
    """His 11-24: "vex.hex" on the About page switches dev mode on; it is kept in this toolbox's settings file."""

    def test_switching_it_is_saved_in_the_settings_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "toolbox.toml"
            path.write_text('[api]\nport = 8850\n', encoding="utf-8")
            dev = DevMode(False, ConfigTableWriter(path))
            dev.set(True)
            self.assertTrue(dev.on)
            saved = tomllib.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved[TABLE], {"enabled": True})
            self.assertEqual(saved["api"], {"port": 8850})  # the rest stays
            dev.set(False)
            self.assertFalse(tomllib.loads(path.read_text(encoding="utf-8"))[TABLE]["enabled"])

    def test_the_word(self) -> None:
        self.assertEqual(WORD, "vex.hex")


if __name__ == "__main__":
    unittest.main()
