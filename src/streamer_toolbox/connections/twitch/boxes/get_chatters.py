import random
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from streamer_toolbox.connections.oauth.oauth_token import OAuthToken
from streamer_toolbox.connections.twitch.boxes.twitch_stream_box import Helix, TwitchStreamBox
from streamer_toolbox.connections.twitch.recent_chatters import RecentChatters
from streamer_toolbox.core.data.box_value import to_number

MOST_MINUTES = 60


class GetChatters(TwitchStreamBox):
    name = "get_chatters"
    label = "Get chatters"
    help = "Who is in your chat right now: the names and how many. Twitch's list is a few minutes late, so " \
           "whoever wrote in chat lately is added (Also who wrote in the last ... minutes)"
    live = True
    outputs = {"count": "number", "names": "list"}
    group = "Chat"
    labels = {"recent_minutes": "Also who wrote in the last ... minutes"}
    hints = {"recent_minutes": "Twitch's list is a few minutes late: who wrote in chat in this time is added even "
                               "if Twitch doesn't list them yet. 0 = only Twitch's list, at most 60"}

    def __init__(self, helix: Helix, me: Callable[[], OAuthToken],
                 pick: Callable[[list], Any] = random.choice,
                 now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
                 recent: RecentChatters | None = None) -> None:
        super().__init__(helix, me, pick, now)
        self._recent = recent

    async def run(self, recent_minutes: float = 10) -> dict[str, Any]:
        self._allowed("moderator:read:chatters")
        answer = await self._helix("GET", "chat/chatters", params={**self._as_moderator(), "first": 1000})
        listed = answer.get("data") or []
        names = [str(c.get("user_name") or c.get("user_login") or "") for c in listed]
        count = answer.get("total", len(names))
        minutes = to_number(recent_minutes) if str(recent_minutes).strip() else 0
        if minutes is None:
            raise ValueError(f"Also who wrote in the last ... minutes: {recent_minutes!r} isn't a number")
        minutes = min(max(minutes, 0), MOST_MINUTES)
        if self._recent is not None and minutes > 0:
            known = {str(c.get("user_login") or c.get("user_name") or "").lower() for c in listed}
            added = [name for login, name in self._recent.since(minutes * 60) if login not in known]
            names += added
            count += len(added)
        return {"count": count, "names": names}
