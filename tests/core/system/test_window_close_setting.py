import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.system.window_close_setting import ASK, BACKGROUND, STOP, WindowCloseSetting


class TestWindowCloseSetting(unittest.TestCase):
    def test_asks_until_chosen_and_keeps_the_rest_of_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "toolbox.toml"
            setting = WindowCloseSetting(path)
            self.assertEqual(ASK, setting.value())  # no file yet
            path.write_text("# mine\n[api]\nport = 8850\n", encoding="utf-8")
            setting.choose(STOP)
            self.assertEqual(STOP, WindowCloseSetting(path).value())  # read from the file: another process wrote it
            self.assertIn("# mine", path.read_text(encoding="utf-8"))
            path.write_text('[window]\non_close = "nap"\n', encoding="utf-8")
            self.assertEqual(ASK, setting.value())  # a choice it doesn't know
            with self.assertRaises(ValueError):
                setting.choose("nap")
            setting.choose(BACKGROUND)
            self.assertEqual(BACKGROUND, setting.value())


if __name__ == "__main__":
    unittest.main()
