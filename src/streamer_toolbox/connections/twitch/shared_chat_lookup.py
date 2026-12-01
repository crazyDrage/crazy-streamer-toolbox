from typing import Any

from streamer_toolbox.connections.twitch.boxes.twitch_channel_box import Helix

NOT_SHARED: dict[str, Any] = {"active": False, "channels": [], "channel_logins": [], "host": "", "host_login": "",
                              "session_id": ""}


class SharedChatLookup:
    """Is a channel in a shared chat (a collab) right now, and with whom (his 12-01). Twitch's "Get Shared Chat
    Session" gives ids only (an empty list when there is none), so the names come from a second question (users).
    What it gives is what the shared chat events give: active, channels / channel_logins (the other channels in
    it, not this one), host / host_login, session_id."""

    def __init__(self, helix: Helix) -> None:
        self._helix = helix

    async def now(self, user_id: str) -> dict[str, Any]:
        answer = await self._helix("GET", "shared_chat/session", params={"broadcaster_id": user_id})
        session = (answer.get("data") or [None])[0] if isinstance(answer, dict) else None
        if not session:
            return dict(NOT_SHARED)
        host = str(session.get("host_broadcaster_id") or "")
        others = [str(p.get("broadcaster_id") or "") for p in session.get("participants") or []]
        others = [other for other in others if other and other != user_id]
        wanted = list(dict.fromkeys([*others, host] if host else others))
        users = {}
        if wanted:
            found = await self._helix("GET", "users", params=[("id", user) for user in wanted])
            users = {str(u.get("id")): u for u in (found.get("data") or [])}

        def name(user: str) -> tuple[str, str]:
            u = users.get(user, {})
            return str(u.get("display_name") or u.get("login") or user), str(u.get("login") or "")
        return {"active": True, "channels": [name(other)[0] for other in others],
                "channel_logins": [name(other)[1] for other in others],
                "host": name(host)[0] if host else "", "host_login": name(host)[1] if host else "",
                "session_id": str(session.get("session_id") or "")}
