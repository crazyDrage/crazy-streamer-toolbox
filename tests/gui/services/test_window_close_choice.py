import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.system.window_close_setting import BACKGROUND, STOP, WindowCloseSetting

from streamer_toolbox.gui.services.window_close_choice import WindowCloseChoice


class TestWindowCloseChoice(unittest.TestCase):
    """His 12-13: closing the window asks whether the toolbox keeps running in the background."""

    def setUp(self) -> None:
        self.stopped: list[bool] = []
        self.asked: list[bool] = []
        self.stopping = False

    def choice(self, answer: bool | None) -> WindowCloseChoice:
        def ask() -> bool:
            self.asked.append(True)
            return bool(answer)

        return WindowCloseChoice(lambda: self.stopped.append(True), lambda: self.stopping,
                                 None if answer is None else ask)

    def test_yes_keeps_it_running(self) -> None:
        self.choice(True)()
        self.assertEqual(([True], []), (self.asked, self.stopped))

    def test_no_stops_it(self) -> None:
        self.choice(False)()
        self.assertEqual(([True], [True]), (self.asked, self.stopped))

    def test_without_a_question_it_stops_as_before(self) -> None:
        self.choice(None)()
        self.assertEqual(([], [True]), (self.asked, self.stopped))

    def test_a_remembered_choice_asks_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            setting = WindowCloseSetting(Path(tmp) / "toolbox.toml")
            setting.choose(BACKGROUND)
            WindowCloseChoice(lambda: self.stopped.append(True), lambda: False, lambda: False, setting)()
            self.assertEqual([], self.stopped)
            setting.choose(STOP)
            WindowCloseChoice(lambda: self.stopped.append(True), lambda: False, lambda: True, setting)()
            self.assertEqual([True], self.stopped)

    def test_a_window_that_went_with_a_stop_asks_nothing(self) -> None:
        self.stopping = True
        self.choice(True)()
        self.assertEqual(([], []), (self.asked, self.stopped))


if __name__ == "__main__":
    unittest.main()
