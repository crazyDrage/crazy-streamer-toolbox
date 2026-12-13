import tempfile
import tomllib
import unittest
from pathlib import Path

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.media.sound_output import SoundOutput


class TestSoundOutput(unittest.TestCase):
    """His 12-12: the toolbox's own sound output, kept in toolbox.toml next to the sound folder."""

    def test_the_choice_is_kept_next_to_the_sound_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "toolbox.toml"
            path.write_text('[sound]\nfolder = "C:/sounds"\n', encoding="utf-8")
            output = SoundOutput({"folder": "C:/sounds"}, ConfigTableWriter(path))
            self.assertEqual(output.name, "")
            output.choose(" SFX (Elgato Virtual Audio) ")
            self.assertEqual(output.name, "SFX (Elgato Virtual Audio)")
            saved = tomllib.loads(path.read_text(encoding="utf-8"))["sound"]
            self.assertEqual(saved, {"folder": "C:/sounds", "output": "SFX (Elgato Virtual Audio)"})
            again = SoundOutput(saved, ConfigTableWriter(path))
            self.assertEqual(again.name, "SFX (Elgato Virtual Audio)")
            again.choose("")
            self.assertEqual(tomllib.loads(path.read_text(encoding="utf-8"))["sound"]["output"], "")


if __name__ == "__main__":
    unittest.main()
