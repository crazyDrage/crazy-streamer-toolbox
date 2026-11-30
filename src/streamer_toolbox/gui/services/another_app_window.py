import subprocess
from pathlib import Path
from typing import Callable, Sequence

from streamer_toolbox.gui.services.app_window_page_opener import installed_browsers

LOCK = "lockfile"  # Edge / Chrome keep it in their profile folder only while they run (gone even after a kill)
SMALLEST = (400, 300)


class AnotherAppWindow:
    """One more toolbox window next to the open one (his round 96: "Middle mouse click will open an edge window
    with address bar and everything. It should open a toolbox window"). The toolbox window is Edge with a profile
    of its own (AppWindowPageOpener); started again with that profile, Edge hands the page to the running one,
    which opens it as one more app window: no tabs, no address bar. Only while that window runs: else there is
    nothing to hand it to, and the page opens the browser's own way."""

    def __init__(self, profile_dir: Path, browsers: Sequence[Path] | None = None,
                 launch: Callable[[list[str]], object] = subprocess.Popen) -> None:
        self._profile_dir = profile_dir
        self._browsers = installed_browsers() if browsers is None else browsers
        self._launch = launch

    def open(self, url: str, width: int, height: int) -> bool:
        """The page in one more toolbox window of that size; False when no toolbox window is open."""
        browser = self._browser()
        if browser is None or not (self._profile_dir / LOCK).exists():
            return False
        width, height = max(width, SMALLEST[0]), max(height, SMALLEST[1])
        self._launch([str(browser), f"--app={url}", f"--window-size={width},{height}",
                      f"--user-data-dir={self._profile_dir}", "--no-first-run", "--no-default-browser-check"])
        return True

    def _browser(self) -> Path | None:
        return next((b for b in self._browsers if b.exists()), None)
