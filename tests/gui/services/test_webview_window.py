import tempfile
import time
import unittest
from pathlib import Path

from streamer_toolbox.core.system.window_close_setting import ASK, BACKGROUND, STOP, WindowCloseSetting
from streamer_toolbox.gui.services.webview_window import WebviewWindow
from tests.fakes.fake_webview import FakeWebview


class TestWebviewWindow(unittest.TestCase):
    """His 12-13: the toolbox's own window asks before it closes, and Remember keeps the answer."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)
        self.setting = WindowCloseSetting(self.folder / "toolbox.toml")
        self.webview = FakeWebview()
        self.stopped: list[bool] = []
        self.answers: list[tuple[str, bool]] = []
        self.hideable = True
        self.window = WebviewWindow(self.webview, "toolbox", self.setting, lambda: self.stopped.append(True),
                                    lambda: self.answers.pop(0), self.folder / "web", hideable=lambda: self.hideable)
        self.fake = self.webview.window

    def tearDown(self) -> None:
        self._dir.cleanup()

    def x(self) -> bool:
        closes = self.fake.close()
        time.sleep(0.05)  # hide / minimize run on a thread of their own
        return closes

    def test_cancel_keeps_the_window(self) -> None:
        self.answers.append(("cancel", False))
        self.assertFalse(self.x())
        self.assertEqual(([], []), (self.fake.done, self.stopped))

    def test_in_the_background_hides_it_and_the_tray_brings_it_back(self) -> None:
        self.answers.append((BACKGROUND, False))
        self.assertFalse(self.x())
        self.assertEqual((["hide"], []), (self.fake.done, self.stopped))
        self.window.show()
        self.assertEqual(["hide", "show", "restore"], self.fake.done)
        self.assertEqual(ASK, self.setting.value())  # not remembered: asks again next time

    def test_stop_hides_it_and_stops_the_toolbox(self) -> None:
        self.answers.append((STOP, False))
        self.assertFalse(self.x())  # it goes for good once the launcher ended
        self.assertEqual((["hide"], [True]), (self.fake.done, self.stopped))

    def test_remember_answers_from_then_on(self) -> None:
        self.answers.append((BACKGROUND, True))
        self.x()
        self.assertEqual(BACKGROUND, self.setting.value())
        self.x()  # no question left to pop: it didn't ask
        self.assertEqual(["hide", "hide"], self.fake.done)

    def test_without_a_tray_icon_it_minimizes(self) -> None:
        self.hideable = False
        self.setting.choose(BACKGROUND)
        self.x()
        self.assertEqual(["minimize"], self.fake.done)

    def test_text_can_be_selected_and_copied(self) -> None:
        self.assertTrue(self.webview.window_options["text_select"])  # his 12-13: "I can't copy text"

    def test_a_middle_click_on_a_toolbox_page_opens_a_toolbox_window(self) -> None:
        self.window.open("http://127.0.0.1:8850")
        self.assertTrue(self.window.new_window("http://127.0.0.1:8850/flows/edit?flow=x"))
        time.sleep(0.05)  # made on a thread of its own
        self.assertEqual(["http://127.0.0.1:8850/flows/edit?flow=x"], [w.url for w in self.webview.extra])

    def test_other_addresses_go_to_the_browser(self) -> None:
        self.window.open("http://127.0.0.1:8850")
        self.assertFalse(self.window.new_window("https://www.twitch.tv/example"))
        self.assertFalse(self.window.new_window("http://127.0.0.1:8851/"))  # another toolbox
        self.assertEqual([], self.webview.extra)

    def test_the_extra_windows_go_when_the_launcher_ends(self) -> None:
        def launcher() -> int:
            self.window.open("http://127.0.0.1:8850")
            self.window.new_window("http://127.0.0.1:8850/live")
            time.sleep(0.05)
            return 0

        self.window.run(launcher)
        self.assertEqual(["destroy"], self.webview.extra[0].done)

    def extra(self):
        self.window.open("http://127.0.0.1:8850")
        self.fake.done.clear()
        self.window.new_window("http://127.0.0.1:8850/live")
        time.sleep(0.05)
        return self.webview.extra[-1]

    def test_the_main_window_with_another_open_hides_without_asking(self) -> None:
        """His 12-23: "only ask about closing if the last window is closing"."""
        self.extra()
        self.assertFalse(self.x())  # no answer to pop: it didn't ask
        self.assertEqual((["hide"], []), (self.fake.done, self.stopped))

    def test_an_extra_window_closes_without_asking_while_the_main_one_is_open(self) -> None:
        self.assertTrue(self.extra().close())
        self.answers.append((BACKGROUND, False))
        self.assertFalse(self.x())  # now the main window is the last one: it asks
        self.assertEqual([], self.answers)

    def test_the_last_window_asks_stop_stops(self) -> None:
        other = self.extra()
        self.x()  # main hidden, no question
        self.answers.append((STOP, False))
        self.assertTrue(other.close())
        self.assertEqual([True], self.stopped)

    def test_the_last_window_asks_cancel_keeps_it(self) -> None:
        other = self.extra()
        self.x()
        self.answers.append(("cancel", False))
        self.assertFalse(other.close())
        self.answers.append((BACKGROUND, False))
        self.assertTrue(other.close())  # in the background: it closes, the tray brings the main window back
        self.assertEqual([], self.stopped)

    def test_without_a_tray_the_main_window_minimizes_and_stays_counted(self) -> None:
        self.hideable = False
        other = self.extra()
        self.x()
        self.assertEqual(["minimize"], self.fake.done)
        self.assertTrue(other.close())  # the minimized main window is still open: no question

    def test_run_opens_the_page_and_the_window_goes_when_the_launcher_ends(self) -> None:
        def launcher() -> int:
            self.window.open("http://127.0.0.1:8850")
            return 3

        self.assertEqual(3, self.window.run(launcher))
        self.assertEqual("http://127.0.0.1:8850", self.fake.url)
        self.assertEqual(["load", "show", "restore", "destroy"], self.fake.done)
        self.assertTrue(self.fake.close())  # closing after the end asks nothing
        self.assertEqual(("edgechromium", False), (self.webview.started["gui"], self.webview.started["private_mode"]))
        self.assertTrue(self.webview.settings["ALLOW_DOWNLOADS"])


if __name__ == "__main__":
    unittest.main()
