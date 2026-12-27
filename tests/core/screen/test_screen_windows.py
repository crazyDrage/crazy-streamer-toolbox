import asyncio
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.screen.screen_window import KEY_PRESSED, ScreenWindow
from streamer_toolbox.core.screen.screen_window_setting import ScreenWindowSetting
from streamer_toolbox.core.screen.screen_window_store import ScreenWindowStore
from streamer_toolbox.core.screen.screen_windows import ScreenWindows
from tests.fakes.fake_helper_process import FakeHelperProcess
from tests.fakes.fake_monitor_finder import FakeMonitorFinder

MAIN, SECOND = r"\\.\DISPLAY1", r"\\.\DISPLAY2"


class ScreenWindowsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.store = ScreenWindowStore(Path(self.folder.name) / "screen_windows.json")
        self.helpers: list[FakeHelperProcess] = []

    def tearDown(self):
        self.folder.cleanup()

    def _make(self, setting, on_save) -> ScreenWindow:
        helper = FakeHelperProcess()
        self.helpers.append(helper)
        return ScreenWindow(setting, FakeMonitorFinder(), helper, lambda name: name, {"chat": 1920}.get,
                            lambda: ["chat"], on_save)

    def test_there_is_always_one(self):
        windows = ScreenWindows(self.store, self._make)
        self.assertEqual(len(windows.all()), 1)
        windows.remove(0)
        self.assertEqual(len(windows.all()), 1)

    def test_add_takes_the_next_free_monitor_and_keeps_all(self):
        windows = ScreenWindows(self.store, self._make)
        windows.all()[0].save(ScreenWindowSetting(widget="chat", visible=40, key_show="F13", open_at_start=True))
        self.assertEqual(windows.add(), 1)
        added = windows.all()[1].setting()
        self.assertEqual((added.widget, added.visible, added.monitor), ("chat", 40, SECOND))
        self.assertEqual((added.key_show, added.open_at_start), ("", False))
        self.assertEqual([s.monitor for s in self.store.load()], ["", SECOND])
        windows.add()  # no monitor left: the one before it
        self.assertEqual(windows.all()[2].setting().monitor, SECOND)

    def test_remove_closes_it(self):
        windows = ScreenWindows(self.store, self._make)
        windows.all()[0].save(ScreenWindowSetting(widget="chat"))
        windows.add()
        windows.all()[1].open()
        windows.remove(1)
        self.assertFalse(self.helpers[1].running())
        self.assertEqual(len(self.store.load()), 1)

    def test_keys_reach_every_window(self):
        self.store.save([ScreenWindowSetting(widget="chat", key_show="F13"),
                         ScreenWindowSetting(widget="chat", monitor=SECOND, key_show="F14")])
        windows = ScreenWindows(self.store, self._make)
        self.assertTrue(windows.wants_key("F14"))
        self.assertFalse(windows.wants_key("F15"))
        for window in windows.all():
            window.open()
        asyncio.run(windows.on_event(KEY_PRESSED, {"key": "F14"}))
        self.assertEqual([w.shown() for w in windows.all()], [True, False])

    def test_start_and_close_go_to_all(self):
        self.store.save([ScreenWindowSetting(widget="chat", open_at_start=True),
                         ScreenWindowSetting(widget="chat", monitor=SECOND, open_at_start=True)])
        windows = ScreenWindows(self.store, self._make)
        windows.start()
        self.assertTrue(all(h.running() for h in self.helpers))
        windows.close()
        self.assertFalse(any(h.running() for h in self.helpers))


if __name__ == "__main__":
    unittest.main()
