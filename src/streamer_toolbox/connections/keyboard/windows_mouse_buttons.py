import sys
import threading
from collections.abc import Callable

from streamer_toolbox.connections.keyboard.key_groups import MOUSE_VK
from streamer_toolbox.connections.keyboard.key_name import KeyName
from streamer_toolbox.core.interfaces.key_listener import KeyListener

HELD_VK = {"ctrl": (0x11,), "alt": (0x12,), "shift": (0x10,), "win": (0x5B, 0x5C)}
EVERY = 0.01  # seconds between looks; a click lasts longer than that


class WindowsMouseButtons(KeyListener):
    """The mouse's buttons as keys for a Key trigger (his 12-22: "mouse"), e.g. "mouse_back" or
    "ctrl+mouse_middle". It asks Windows for the buttons' state a hundred times a second instead of hooking the
    mouse: a hook would run for every mouse move, and a busy toolbox could make the pointer lag mid-game. Left and
    right too (his 12-22: "Sometimes you may want that, for example for an mouse overlay"); a click only becomes
    an event when a flow names that button. Does nothing off Windows."""

    def __init__(self, down: Callable[[int], bool] | None = None) -> None:
        self._down = down or _windows_down
        self._on_key: Callable[[str], None] | None = None
        self._was: set[int] = set()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, on_key: Callable[[str], None]) -> None:
        self.stop()
        self._on_key = on_key
        if sys.platform != "win32" and self._down is _windows_down:
            return
        self._was = {vk for vk in MOUSE_VK if self._down(vk)}  # a button held at the start is no press
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="mouse buttons", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1)
            self._thread = None

    def look(self) -> None:
        """One look at the buttons: a button that went down since the last look is a press."""
        now = {vk for vk in MOUSE_VK if self._down(vk)}
        for vk in sorted(now - self._was):
            held = [m for m, vks in HELD_VK.items() if any(self._down(v) for v in vks)]
            if self._on_key is not None:
                self._on_key(KeyName.join(held, MOUSE_VK[vk]))
        self._was = now

    def _run(self) -> None:
        while not self._stop.wait(EVERY):
            self.look()


def _windows_down(vk: int) -> bool:
    import ctypes  # only on Windows

    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
