import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Sequence

from streamer_toolbox.core.interfaces.page_opener import PageOpener

# Chromium browsers can show a page as an app: own window and taskbar entry, no tabs or address bar.
DEFAULT_BROWSERS = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
)
# on Linux (and anywhere else) they are found by their command's name
BROWSER_COMMANDS = ("microsoft-edge", "microsoft-edge-stable", "google-chrome", "google-chrome-stable",
                    "chromium", "chromium-browser", "brave-browser")


def installed_browsers(which: Callable[[str], str | None] = shutil.which) -> tuple[Path, ...]:
    """Where to look for a Chromium browser: Windows' usual folders, then the commands on the PATH."""
    found = (which(command) for command in BROWSER_COMMANDS)
    return DEFAULT_BROWSERS + tuple(Path(path) for path in found if path)
# the lean window (his 2026-11-03: "a different start option", the default stays): Edge's extras off and one
# page process. Measured on the demo toolbox (3 runs, 30 s): 237-251 MB instead of 284-368 MB, and Edge stops
# downloading its components into the window's profile (~400 MB on disk in the test settings)
LEAN_FLAGS = ("--disable-extensions", "--disable-sync", "--disable-background-networking",
              "--disable-component-update", "--disable-default-apps", "--no-pings",
              "--disable-features=msEdgeSidebarV2,msImplicitSignin,Translate,EdgeCollections,msShoppingTrigger",
              "--renderer-process-limit=1")
# his v0.4.0-dev.1 start (2026-11-07): with a new profile, Edge's very first start closed the window "short after"
# and the toolbox took it for his X. A new profile's window that closes this soon is opened once more
FIRST_START_SECONDS = 15.0


class AppWindowPageOpener(PageOpener):
    """Opens the dashboard in its own app window via Edge, Chrome or another Chromium browser (Windows and
    Linux); falls back when none is installed.

    With a profile folder the window gets a browser process of its own (not handed to an Edge that's already
    open), so the process ends when the window is closed and on_closed runs (the X: WindowCloseChoice asks
    whether the toolbox keeps running). Opened again while one is open (the tray's Open), the new window joins
    that browser process: on_closed runs once, when the last one is closed."""

    def __init__(self, fallback: PageOpener, browsers: Sequence[Path] | None = None,
                 launch: Callable[[list[str]], object] = subprocess.Popen,
                 window_size: tuple[int, int] = (1280, 800), profile_dir: Path | None = None,
                 on_closed: Callable[[], None] | None = None, flags: Sequence[str] = ()) -> None:
        """flags: more browser options, e.g. LEAN_FLAGS."""
        self._fallback = fallback
        self._browsers = installed_browsers() if browsers is None else browsers
        self._launch = launch
        self._window_size = window_size
        self._profile_dir = profile_dir
        self._on_closed = on_closed
        self._flags = list(flags)
        self._watching = False  # a window's browser process is being waited for

    def open(self, url: str) -> None:
        browser = next((b for b in self._browsers if b.exists()), None)
        if browser is None:
            self._fallback.open(url)
            return
        width, height = self._window_size
        command = [str(browser), f"--app={url}", f"--window-size={width},{height}"]
        if self._profile_dir is not None:
            command += [f"--user-data-dir={self._profile_dir}", "--no-first-run", "--no-default-browser-check"]
        command += self._flags
        new_profile = self._profile_dir is not None and not self._profile_dir.exists()
        process = self._launch(command)
        if self._profile_dir is not None and self._on_closed is not None and hasattr(process, "wait") \
                and not self._watching:  # a second window's process hands it to the first one's and ends
            self._watching = True
            threading.Thread(target=self._wait_then_close, args=(command, process, new_profile),
                             daemon=True).start()

    def _wait_then_close(self, command: list[str], process, new_profile: bool) -> None:
        started = time.monotonic()
        process.wait()
        if new_profile and time.monotonic() - started < FIRST_START_SECONDS:
            self._wait_then_close(command, self._launch(command), False)  # the browser's first start, not his X
            return
        self._watching = False
        self._on_closed()
