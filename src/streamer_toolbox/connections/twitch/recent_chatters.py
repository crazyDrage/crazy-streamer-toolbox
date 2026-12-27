import time
from collections.abc import Callable
from typing import Any

KEEP = 3600.0  # seconds a writer is remembered at most (Get chatters asks for 60 minutes at most)


class RecentChatters:
    """Who wrote in the channel's own chat lately (his 12-23: "viewer list without bots will not have the current
    viewers. It is a bit delayed"). Twitch's list of who is in chat is updated minutes late; the toolbox hears each
    message at once, so Get chatters adds who wrote within its minutes. A shared chat's messages from the other
    channels don't count: those viewers aren't in this chat."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._seen: dict[str, tuple[str, float]] = {}  # login -> (name as shown, when it last wrote)

    def heard(self, data: dict[str, Any]) -> None:
        """A chat message (the `twitch.chat` event's data)."""
        if data.get("shared"):
            return
        login = str(data.get("user_login") or data.get("user") or "").strip().lstrip("@").lower()
        if not login:
            return
        now = self._clock()
        self._seen.pop(login, None)  # the newest last
        self._seen[login] = (str(data.get("user") or login), now)
        for old in [k for k, (_, when) in self._seen.items() if now - when > KEEP]:
            del self._seen[old]

    def since(self, seconds: float) -> list[tuple[str, str]]:
        """(login, name) of everyone who wrote in the last `seconds`, the one who wrote longest ago first."""
        if seconds <= 0:
            return []
        cut = self._clock() - seconds
        return [(login, name) for login, (name, when) in self._seen.items() if when >= cut]
