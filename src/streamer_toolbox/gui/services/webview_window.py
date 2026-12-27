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

    His 12-23: "only ask about closing if the last window is closing". The main window's X while windows a middle
    click opened are still there only hides it (the tray brings it back; without a tray it minimizes); an extra
    window's X closes it, and asks first when it is the last window open.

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
        self._main_open = True  # False while the main window is hidden (in the background, or X with extras open)
        self._lock = threading.Lock()  # the extra windows' list: made on a thread, closed on their own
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
        def make() -> None:
            window = self._webview.create_window(self._title, url, width=1280, height=800, text_select=True)
            window.events.closing += lambda: self._extra_closing(window)
            with self._lock:
                self._extra.append(window)

        threading.Thread(target=make, daemon=True).start()
        return True

    def show(self) -> None:
        """The tray's Open the toolbox: the window back, also from the background or minimized."""
        self._main_open = True
        self._window.show()
        self._window.restore()

    def run(self, work: Callable[[], int]) -> int:
        result: list[int] = []

        def beside() -> None:
            try:
                result.append(work())
            finally:
                self._ending = True
                with self._lock:
                    extras = list(self._extra)
                for extra in extras:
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
        """The main window's X (pywebview's closing event, on the window's thread): False keeps the window."""
        if self._ending:
            return True
        with self._lock:
            others = bool(self._extra)
        if others:  # not the last window: no question, it goes out of the way
            self._away()
            return False
        choice = self._choice()
        if choice == BACKGROUND:
            log.info("window closed: the toolbox keeps running in the background (tray: Open the toolbox)")
            self._away()
        elif choice == STOP:
            threading.Thread(target=self._window.hide, daemon=True).start()  # goes for good when the launcher ends
            self._stop()
        return False

    def _extra_closing(self, window: Any) -> bool:
        """An extra window's X: it closes; the last window open asks first, like the main window."""
        with self._lock:
            last = not self._ending and not self._main_open and self._extra == [window]
        if last:
            choice = self._choice()
            if choice == STOP:
                self._stop()
            elif choice != BACKGROUND:  # Cancel: it stays
                return False
            else:
                log.info("last window closed: the toolbox keeps running in the background (tray: Open the toolbox)")
        with self._lock:
            if window in self._extra:
                self._extra.remove(window)
        return True

    def _choice(self) -> str:
        """What closing does: the setting, or his answer to the question (kept when he ticked Remember)."""
        choice = self._setting.value()
        if choice == ASK:
            choice, remember = self._question()
            if remember:
                self._setting.choose(choice)
        return choice

    def _away(self) -> None:
        """The main window out of the way: hidden (the tray brings it back), or minimized without a tray."""
        if self._hideable():
            self._main_open = False
            threading.Thread(target=self._window.hide, daemon=True).start()  # not inside its own event
        else:
            threading.Thread(target=self._window.minimize, daemon=True).start()
