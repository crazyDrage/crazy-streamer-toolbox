import logging
import os
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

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
                 flags: Sequence[str] = (), hideable: Callable[[], bool] = lambda: True,
                 new_windows: Callable[[Callable[[str], bool]], None] = lambda decide: None) -> None:
        """hideable: the tray icon is there to bring a hidden window back; without it "in the background"
        minimizes the window instead. new_windows(decide) has a page's new window requests (a middle click) asked
        of decide first (catch_new_windows)."""
        self._webview = webview
        self._title = title
        self._new_windows = new_windows
        self._origin = ""  # the toolbox's own address: its pages open in a window of their own
        self._extra: list[Any] = []  # windows a middle click opened; they go with the toolbox
        self._setting = setting
        self._stop = stop
        self._question = question
        self._storage = storage
        self._flags = list(flags)
        self._hideable = hideable
        self._ending = False  # the launcher ended: the window may close without asking
        # text_select: pywebview turns selecting text off unless asked; his 12-13: copying from the box details
        self._window = webview.create_window(title, html=STARTING, width=size[0], height=size[1], text_select=True)
        self._window.events.closing += self._closing

    def open(self, url: str) -> None:
        """The toolbox answers: its page in the window (the launcher's first start)."""
        parts = urlsplit(url)
        self._origin = f"{parts.scheme}://{parts.netloc}"
        self._window.load_url(url)
        self.show()

    def new_window(self, url: str) -> bool:
        """A page asked for a new window (a middle click on a toolbox link): a toolbox page gets a toolbox window
        of its own, like the Edge app window did (his 12-13). False for any other address: it goes to the
        browser. The extra window closes without asking; the toolbox goes on."""
        parts = urlsplit(url)
        if not self._origin or f"{parts.scheme}://{parts.netloc}" != self._origin:
            return False
        threading.Thread(target=lambda: self._extra.append(self._webview.create_window(
            self._title, url, width=1280, height=800, text_select=True)), daemon=True).start()
        return True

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
                for extra in self._extra:
                    extra.destroy()
                self._window.destroy()

        if self._flags:  # the lean window's browser options (LEAN_FLAGS)
            os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = " ".join(self._flags)
        self._webview.settings["ALLOW_DOWNLOADS"] = True  # an export (.toolbox) is a download
        self._storage.mkdir(parents=True, exist_ok=True)
        self._new_windows(self.new_window)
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
