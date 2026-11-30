import math
import time
from collections.abc import Callable

from streamer_toolbox.core.deck.deck_button import DeckButton


class DeckPresses:
    """What a Live button does when it is pressed again while busy (his 11-25), for every open Live page at once
    (the tablet and the PC share one): "alongside" runs every press; "finish" skips a press while one still runs;
    "seconds" skips a press for again_seconds after the last press that ran (a scene switch: no double press).
    A button is known by its page and its cell (DeckPresses.key)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._running: dict[str, int] = {}  # key → presses still running
        self._last: dict[str, float] = {}  # key → when the last press that ran started

    @staticmethod
    def key(page: str, button: DeckButton) -> str:
        return f"{page}\n{button.x},{button.y}"

    def refused(self, key: str, button: DeckButton) -> str:
        """Why a press isn't run now, e.g. "still running" or "wait 2 s"; "" = it may run."""
        if button.again == "finish" and self._running.get(key):
            return "still running"
        if button.again == "seconds" and key in self._last:
            left = self._last[key] + button.again_seconds - self._clock()
            if left > 0:
                return f"wait {math.ceil(left)} s"
        return ""

    def begin(self, key: str, button: DeckButton) -> str:
        """Like refused, and a press that may run counts from now on (call end when it is done)."""
        reason = self.refused(key, button)
        if not reason:
            self._running[key] = self._running.get(key, 0) + 1
            self._last[key] = self._clock()
        return reason

    def end(self, key: str) -> None:
        self._running[key] -= 1
        if not self._running[key]:
            del self._running[key]
