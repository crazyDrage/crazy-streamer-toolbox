import tempfile
import threading
import unittest
from pathlib import Path

from streamer_toolbox.gui.services.app_window_page_opener import (DEFAULT_BROWSERS, LEAN_FLAGS, AppWindowPageOpener,
                                                                 installed_browsers)
from tests.fakes.fake_browser_process import FakeBrowserProcess
from tests.fakes.fake_page_opener import FakePageOpener


class TestAppWindowPageOpener(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)
        self.launched: list[list[str]] = []
        self.fallback = FakePageOpener()

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_first_installed_browser_opens_app_window(self) -> None:
        chrome = self.folder / "chrome.exe"
        chrome.touch()
        opener = AppWindowPageOpener(self.fallback, [self.folder / "msedge.exe", chrome], self.launched.append)
        opener.open("http://127.0.0.1:8850")
        self.assertEqual(self.launched, [[str(chrome), "--app=http://127.0.0.1:8850", "--window-size=1280,800"]])
        self.assertEqual(self.fallback.opened, [])

    def test_lean_window_adds_its_flags_after_the_profile(self) -> None:
        chrome = self.folder / "chrome.exe"
        chrome.touch()
        opener = AppWindowPageOpener(self.fallback, [chrome], self.launched.append, profile_dir=self.folder / "w",
                                     flags=LEAN_FLAGS)
        opener.open("http://127.0.0.1:8850")
        self.assertEqual(self.launched[0][-len(LEAN_FLAGS):], list(LEAN_FLAGS))
        self.assertIn("--renderer-process-limit=1", self.launched[0])

    def test_own_profile_closing_the_window_runs_on_closed(self) -> None:
        chrome = self.folder / "chrome.exe"
        chrome.touch()
        process = FakeBrowserProcess()
        closed = threading.Event()

        def launch(command: list[str]) -> FakeBrowserProcess:
            self.launched.append(command)
            return process

        (self.folder / "window").mkdir()  # not the first start
        opener = AppWindowPageOpener(self.fallback, [chrome], launch, profile_dir=self.folder / "window",
                                     on_closed=closed.set)
        opener.open("http://127.0.0.1:8850")
        self.assertIn(f"--user-data-dir={self.folder / 'window'}", self.launched[0])
        self.assertFalse(closed.wait(0.05))
        process.close()
        self.assertTrue(closed.wait(2))

    def test_opened_again_while_one_is_open_on_closed_runs_once_for_the_last(self) -> None:
        """His 12-13: the tray's Open while the window is open. The second start hands its window to the first
        browser process and ends at once: that isn't his X."""
        chrome = self.folder / "chrome.exe"
        chrome.touch()
        processes = [FakeBrowserProcess(), FakeBrowserProcess(), FakeBrowserProcess()]
        closed: list[str] = []
        done = threading.Event()

        def launch(command: list[str]) -> FakeBrowserProcess:
            self.launched.append(command)
            return processes[len(self.launched) - 1]

        (self.folder / "window").mkdir()
        opener = AppWindowPageOpener(self.fallback, [chrome], launch, profile_dir=self.folder / "window",
                                     on_closed=lambda: (closed.append("x"), done.set()))
        opener.open("http://127.0.0.1:8850")
        opener.open("http://127.0.0.1:8850")
        processes[1].close()  # the second start's own process: gone at once
        self.assertFalse(done.wait(0.2))
        processes[0].close()  # the last window closed
        self.assertTrue(done.wait(2))
        done.clear()
        opener.open("http://127.0.0.1:8850")  # kept in the background, opened again from the tray
        processes[2].close()
        self.assertTrue(done.wait(2))
        self.assertEqual(["x", "x"], closed)

    def test_a_new_profiles_window_that_closes_at_once_opens_again(self) -> None:
        chrome = self.folder / "chrome.exe"
        chrome.touch()
        processes = [FakeBrowserProcess(), FakeBrowserProcess()]
        closed = threading.Event()

        def launch(command: list[str]) -> FakeBrowserProcess:
            self.launched.append(command)
            return processes[len(self.launched) - 1]

        opener = AppWindowPageOpener(self.fallback, [chrome], launch, profile_dir=self.folder / "new",
                                     on_closed=closed.set)
        opener.open("http://127.0.0.1:8850")
        processes[0].close()  # Edge's first start with a new profile
        self.assertFalse(closed.wait(0.2))
        self.assertEqual(2, len(self.launched))
        self.assertEqual(self.launched[0], self.launched[1])
        processes[1].close()  # his X: the toolbox stops
        self.assertTrue(closed.wait(2))

    def test_no_browser_uses_fallback(self) -> None:
        opener = AppWindowPageOpener(self.fallback, [self.folder / "msedge.exe"], self.launched.append)
        opener.open("http://127.0.0.1:8850")
        self.assertEqual(self.launched, [])
        self.assertEqual(self.fallback.opened, ["http://127.0.0.1:8850"])

    def test_browsers_are_also_found_by_their_command_as_on_linux(self) -> None:
        on_path = {"chromium": "/usr/bin/chromium", "brave-browser": "/usr/bin/brave-browser"}
        found = installed_browsers(on_path.get)
        self.assertEqual(found[:len(DEFAULT_BROWSERS)], DEFAULT_BROWSERS)
        self.assertEqual(found[len(DEFAULT_BROWSERS):], (Path("/usr/bin/chromium"), Path("/usr/bin/brave-browser")))
        self.assertEqual(installed_browsers(lambda command: None), DEFAULT_BROWSERS)


if __name__ == "__main__":
    unittest.main()
