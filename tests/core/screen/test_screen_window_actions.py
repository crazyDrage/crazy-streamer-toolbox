import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.screen.screen_window import ScreenWindow
from streamer_toolbox.core.screen.screen_window_actions import NAME, ScreenWindowActions
from streamer_toolbox.core.screen.screen_window_setting import ScreenWindowSetting
from streamer_toolbox.core.screen.screen_window_store import ScreenWindowStore
from streamer_toolbox.core.screen.screen_windows import ScreenWindows
from tests.fakes.fake_helper_process import FakeHelperProcess
from tests.fakes.fake_monitor_finder import FakeMonitorFinder


class ScreenWindowActionsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        store = ScreenWindowStore(Path(self.folder.name) / "screen_windows.json")
        store.save([ScreenWindowSetting(widget="chat", visible=80), ScreenWindowSetting(widget="")])
        self.helpers: list[FakeHelperProcess] = []
        self.windows = ScreenWindows(store, self._make)
        self.box = ScreenWindowActions(self.windows)

    def tearDown(self):
        self.folder.cleanup()

    def _make(self, setting, on_save) -> ScreenWindow:
        helper = FakeHelperProcess()
        self.helpers.append(helper)
        return ScreenWindow(setting, FakeMonitorFinder(), helper, lambda name: name, {"chat": 1920}.get,
                            lambda: ["chat"], on_save)

    def _last(self, index: int = 0) -> dict:
        return json.loads(self.helpers[index].lines[-1])

    def test_choices(self):
        self.assertEqual(asyncio.run(self.box.choices()), {"": "All of them", "1": "1: chat", "2": "2: no widget"})

    def test_show_opens_and_hide_hides(self):
        self.assertEqual(self.box.run("1", "show", ""), {"shown": 1})
        self.assertTrue(self.helpers[0].running())
        self.assertEqual(self.box.run("1", "hide", ""), {"shown": 0})
        self.assertFalse(self._last()["shown"])
        self.assertTrue(self.helpers[0].running())  # hidden, still open

    def test_switch(self):
        self.box.run("1", "switch", "")
        self.assertTrue(self.windows.all()[0].shown() and self.helpers[0].running())
        self.box.run("1", "switch", "")
        self.assertFalse(self._last()["shown"])

    def test_how_much_it_shows_lasts_until_it_opens_again(self):
        self.box.run("1", "show", "40")
        self.assertEqual(self._last()["alpha"], 102)
        self.box.run("1", "keep", "250 %")
        self.assertEqual(self._last()["alpha"], 255)
        self.assertEqual(self.windows.all()[0].setting().visible, 80)
        self.windows.all()[0].close()
        self.windows.all()[0].open()
        self.assertEqual(self._last()["alpha"], 204)

    def test_all_of_them_skips_one_that_cant_open(self):
        self.assertEqual(self.box.run("", "show", ""), {"shown": 1})

    def test_mistakes(self):
        with self.assertRaises(KeyError):
            self.box.run("3", "show", "")
        with self.assertRaises(ValueError):
            self.box.run("1", "blink", "")
        with self.assertRaises(ValueError):
            self.box.run("1", "show", "lots")
        with self.assertRaisesRegex(ValueError, "pick a widget"):
            self.box.run("2", "show", "")

    def test_the_box(self):
        actions = ActionRegistry()
        self.box.add_to(actions)
        self.assertEqual(asyncio.run(actions.run(NAME, window="1", how="show")), {"shown": 1})


if __name__ == "__main__":
    unittest.main()
