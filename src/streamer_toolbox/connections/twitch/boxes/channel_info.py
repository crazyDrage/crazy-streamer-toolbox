from typing import Any

from streamer_toolbox.connections.twitch.boxes.twitch_channel_box import TwitchChannelBox, _first, _time


class ChannelInfo(TwitchChannelBox):
    """A channel now: yours, or (his 12-10, a raid's "was playing ... with the title ...") anyone's by name. The
    Account field stays which of your accounts asks; User is whose channel."""

    name = "get_channel"
    label = "Get channel info"
    help = "A channel now: live or not, viewers, how long it is live, title, category, tags. User empty: your " \
           "channel; a name (a raider's): theirs"
    live = True
    outputs = {"live": "yes/no", "viewers": "number", "uptime_seconds": "number", "title": "text",
               "category": "text", "tags": "list"}
    group = "Stream"
    hints = {"user": "Whose channel, e.g. a raider's name (wire it from the raid's user_login). Empty: yours"}

    async def run(self, user: str = "") -> dict[str, Any]:
        who = (await self._user(user))["id"] if str(user or "").strip() else self._me().user_id
        info = _first(await self._helix("GET", "channels", params={"broadcaster_id": who}))
        live = _first(await self._helix("GET", "streams", params={"user_id": who}))
        started = _time(live.get("started_at"))
        return {"live": bool(live), "viewers": live.get("viewer_count", 0),
                "uptime_seconds": round((self._now() - started).total_seconds()) if started else 0,
                "title": info.get("title", ""), "category": info.get("game_name", ""), "tags": info.get("tags", [])}
