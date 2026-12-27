import asyncio
import json
import unittest

from streamer_toolbox.core.screen.screen_window import KEY_PRESSED, ScreenWindow
from streamer_toolbox.core.screen.screen_window_setting import ScreenWindowSetting
from tests.fakes.fake_helper_process import FakeHelperProcess
from tests.fakes.fake_monitor_finder import FakeMonitorFinder

WIDGETS = {"chat": 1920, "design": 1280}


class ScreenWindowTest(unittest.TestCase):
    def setUp(self):
        self.saves = 0
        self.helper = FakeHelperProcess()
        self.monitors = FakeMonitorFinder()
        self.window = ScreenWindow(ScreenWindowSetting(), self.monitors, self.helper,
                                   lambda name: f"http://x/overlay/widget/{name}", WIDGETS.get, lambda: list(WIDGETS),
                                   self._saved)

    def _saved(self):
        self.saves += 1

    def _last(self) -> dict:
        return json.loads(self.helper.lines[-1])

    def _press(self, key: str) -> None:
        asyncio.run(self.window.on_event(KEY_PRESSED, {"key": key}))

    def test_needs_a_widget(self):
        self.assertEqual(self.window.open(), "pick a widget first")
        self.assertFalse(self.helper.running())

    def test_a_widget_that_is_gone(self):
        self.window.save(ScreenWindowSetting(widget="old"))
        self.assertIn("no widget 'old'", self.window.open())

    def test_no_monitors(self):
        self.monitors.found = []
        self.window.save(ScreenWindowSetting(widget="chat"))
        self.assertIn("no monitor", self.window.open())

    def test_open_sends_the_whole_state(self):
        self.window.save(ScreenWindowSetting(widget="design", monitor=r"\\.\DISPLAY2", visible=60,
                                             hide_from_capture=True))
        self.assertEqual(self.window.open(), "")
        self.assertEqual(self._last(), {"url": "http://x/overlay/widget/design", "rect": [-1920, 357, 1920, 1080],
                                        "alpha": 153, "click_through": True, "hide_from_capture": True,
                                        "fit": 1280, "shown": True})

    def test_unknown_monitor_means_the_main_one_and_no_fit_sends_0(self):
        self.window.save(ScreenWindowSetting(widget="chat", monitor="gone", fit=False))
        self.window.open()
        self.assertEqual(self._last()["rect"], [0, 0, 2560, 1440])
        self.assertEqual(self._last()["fit"], 0)

    def test_a_change_goes_to_the_open_window_and_is_kept(self):
        self.window.save(ScreenWindowSetting(widget="chat"))
        self.window.save(self.window.setting().with_(visible=50))
        self.assertEqual(self.helper.lines, [])  # not open yet
        self.window.open()
        self.window.save(self.window.setting().with_(click_through=False))
        self.assertFalse(self._last()["click_through"])
        self.assertFalse(self.window.setting().click_through)
        self.assertEqual(self.saves, 3)

    def test_hotkeys_toggle_for_this_run(self):
        self.window.save(ScreenWindowSetting(widget="chat", key_show="F13", key_click="F14"))
        self.window.open()
        self._press("F13")
        self.assertFalse(self._last()["shown"])
        self._press("F14")
        self.assertFalse(self._last()["click_through"])
        self.assertTrue(self.window.setting().click_through)
        self.window.close()
        self.window.open()
        self.assertTrue(self._last()["shown"])
        self.assertTrue(self._last()["click_through"])

    def test_hotkeys_do_nothing_while_closed(self):
        self.window.save(ScreenWindowSetting(widget="chat", key_show="F13"))
        self._press("F13")
        self.assertEqual(self.helper.lines, [])

    def test_learning_a_key(self):
        self.assertFalse(self.window.wants_key("F15"))
        self.window.learn("key_show")
        self.assertTrue(self.window.wants_key("F15"))
        self._press("F15")
        self.assertEqual(self.window.setting().key_show, "F15")
        self.assertEqual(self.window.learning(), "")
        self.assertTrue(self.window.wants_key("F15"))
        self.assertFalse(self.window.wants_key("F16"))

    def test_other_events_are_left_alone(self):
        self.window.learn("key_show")
        asyncio.run(self.window.on_event("twitch.follow", {"key": "F1"}))
        self.assertEqual(self.window.setting().key_show, "")

    def test_open_at_start(self):
        self.window.start()
        self.assertFalse(self.helper.running())
        self.window.save(ScreenWindowSetting(widget="chat", open_at_start=True))
        self.window.start()
        self.assertTrue(self.helper.running())

    def test_helper_that_does_not_start(self):
        self.helper.can_start = False
        self.window.save(ScreenWindowSetting(widget="chat"))
        self.assertIn("didn't start", self.window.open())


if __name__ == "__main__":
    unittest.main()
