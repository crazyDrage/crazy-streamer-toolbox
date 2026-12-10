import asyncio
import re
import webbrowser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse
from urllib.request import url2pathname

from streamer_toolbox.core.interfaces.box import Box

WEB = ("http", "https")
PAGES = (".html", ".htm")  # files on this PC: pages only. On Windows the browser call is os.startfile, which would
# run a program (file:///...exe) instead of showing it
LOCAL_PATH = re.compile(r"^([A-Za-z]:[\\/]|\\\\|/)")  # C:\..., \\server\..., /home/...


class OpenWebsite(Box):
    """His 12-02: "I need a box to open a website on the standart browser"; his 12-02 later: a page on this PC
    (SAMMI's bridge.html) has to open too."""

    name = "open_website"
    label = "Open website"
    help = "Opens a web address in the PC's default browser (a new tab when it is open already). Doesn't wait: " \
           "the flow goes on at once. http:// and https:// addresses (one without gets https://), or a page " \
           "on this PC: file:///C:/.../bridge.html or C:\\...\\bridge.html (.html / .htm files only)"
    group = "Programs"
    flow_only = True
    labels = {"url": "Web address"}
    hints = {"url": "e.g. https://twitch.tv/${box.t1.user_login}, twitch.tv/crazydrage or "
                    "file:///C:/.../bridge.html"}
    outputs = {"url": "text"}

    def __init__(self, open_page: Callable[[str], Any] = webbrowser.open) -> None:
        self._open = open_page

    async def run(self, url: str) -> dict[str, Any]:
        address = self._address(str(url or "").strip())
        if await asyncio.to_thread(self._open, address) is False:
            raise RuntimeError(f"no browser opened {address}")
        return {"url": address}

    @staticmethod
    def _address(text: str) -> str:
        if not text:
            raise ValueError("no web address")
        if text.lower().startswith("file:"):
            return OpenWebsite._page(Path(url2pathname(urlparse(text).path)))
        if LOCAL_PATH.match(text):
            return OpenWebsite._page(Path(text))
        address = text if "://" in text else "https://" + text
        parts = urlparse(address)
        if parts.scheme.lower() not in WEB or not parts.netloc:
            raise ValueError(f"not a web address: {address!r} (http://, https:// or an .html file on this PC)")
        return address

    @staticmethod
    def _page(path: Path) -> str:
        if path.suffix.lower() not in PAGES:
            raise ValueError(f"only pages (.html, .htm) open from this PC, not {path.name!r}")
        if not path.is_file():
            raise FileNotFoundError(f"no such page on this PC: {path}")
        return path.resolve().as_uri()
