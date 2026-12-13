import logging
import os
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from streamer_toolbox.core.interfaces.page_opener import PageOpener
from streamer_toolbox.core.system.window_close_setting import ASK, BACKGROUND, STOP, WindowCloseSetting

log = logging.getLogger(__name__)
STARTING = ("<body style='background:#121212;color:#ddd;font-family:sans-serif;display:flex;align-items:center;"
            "justify-content:center;height:95vh'>Starting the toolbox ...</body>")


class WebviewWindow(PageOpener):
    """The toolbox's own window (his 12-13: "ask before closing the window"): pywebview on WebView2, the engine
    Edge has, inside the starter. Unlike an Edge app window its X can be held: it asks (or does what he chose to
    remember, WindowCloseSetting) to keep the toolbox running in the background (the window hides; the tray
    brings it back), stop it, or cancel.

    run(work) shows the window and runs work (the launcher) beside it; when work ends, the window goes. pywebview
    must have the program's main thread."""

    def __init__(self, webview: Any, title: str, setting: WindowCloseSetting, stop: Callable[[], None],
                 question: Callable[[], tuple[str, bool]], storage: Path, size: tuple[int, int] = (1280, 800),
                 flags: Sequence[str] = (), hideable: Callable[[], bool] = lambda: True) -> None:
        """hideable: the tray icon is there to bring a hidden window back; without it "in the background"
        minimizes the window instead."""
        self._webview = webview
        self._setting = setting
        self._stop = stop
        self._question = question
        self._storage = storage
        self._flags = list(flags)
        self._hideable = hideable
        self._ending = False  # the launcher ended: the window may close without asking
        self._window = webview.create_window(title, html=STARTING, width=size[0], height=size[1])
        self._window.events.closing += self._closing

    def open(self, url: str) -> None:
        """The toolbox answers: its page in the window (the launcher's first start)."""
        self._window.load_url(url)
        self.show()

    def show(self) -> None:
        """The tray's Open the toolbox: the window back, also from the background or minimized."""
        self._window.show()
        self._window.restore()

    def run(self, work: Callable[[], int]) -> int:
        result: list[int] = []

        def beside() -> None:
            try:
                result.append(work())
            finally:
                self._ending = True
                self._window.destroy()

        if self._flags:  # the lean window's browser options (LEAN_FLAGS)
            os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = " ".join(self._flags)
        self._webview.settings["ALLOW_DOWNLOADS"] = True  # an export (.toolbox) is a download
        self._storage.mkdir(parents=True, exist_ok=True)
        self._webview.start(beside, gui="edgechromium", private_mode=False, storage_path=str(self._storage))
        return result[0] if result else 0

    def _closing(self) -> bool:
        """The X (pywebview's closing event, on the window's thread): False keeps the window."""
        if self._ending:
            return True
        choice = self._setting.value()
        if choice == ASK:
            choice, remember = self._question()
            if remember:
                self._setting.choose(choice)
        if choice == BACKGROUND:
            log.info("window closed: the toolbox keeps running in the background (tray: Open the toolbox)")
            away = self._window.hide if self._hideable() else self._window.minimize
            threading.Thread(target=away, daemon=True).start()  # not inside its own event
        elif choice == STOP:
            threading.Thread(target=self._window.hide, daemon=True).start()  # goes for good when the launcher ends
            self._stop()
        return False
