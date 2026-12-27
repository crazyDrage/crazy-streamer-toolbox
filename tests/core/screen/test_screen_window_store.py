import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.screen.screen_window_setting import ScreenWindowSetting
from streamer_toolbox.core.screen.screen_window_store import ScreenWindowStore


class ScreenWindowStoreTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "screen_windows.json"
        self.before = Path(self.folder.name) / "screen_window.json"
        self.store = ScreenWindowStore(self.path, self.before)

    def tearDown(self):
        self.folder.cleanup()

    def test_missing_files_give_none(self):
        self.assertEqual(self.store.load(), [])

    def test_saved_come_back_in_order(self):
        settings = [ScreenWindowSetting(widget="chat", visible=70), ScreenWindowSetting(widget="alerts")]
        self.store.save(settings)
        self.assertEqual(ScreenWindowStore(self.path).load(), settings)

    def test_the_one_from_before_is_read_until_the_list_is_saved(self):
        self.before.write_text('{"widget": "testing", "visible": 30}', encoding="utf-8")
        self.assertEqual(self.store.load(), [ScreenWindowSetting(widget="testing", visible=30)])
        self.store.save([ScreenWindowSetting(widget="chat")])
        self.assertEqual(self.store.load(), [ScreenWindowSetting(widget="chat")])

    def test_broken_file_gives_none(self):
        self.path.write_text("{oops", encoding="utf-8")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.store.load(), [])


if __name__ == "__main__":
    unittest.main()
