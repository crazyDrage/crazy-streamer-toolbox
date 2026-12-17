from typing import Any

from streamer_toolbox.connections.twitch.boxes.twitch_channel_box import TwitchChannelBox
from streamer_toolbox.connections.twitch.shared_chat_lookup import SharedChatLookup


class SharedChat(TwitchChannelBox):
    """His 12-01: "can we see if the shared chat is enabled?" Asks Twitch now (the shared chat triggers say when
    it changes)."""

    name = "shared_chat"
    label = "Get shared chat"
    help = ("Is your chat shared with other channels right now (a collab)? active, the other channels in it "
            "(channels: their names, channel_logins), the host channel; account = the channel it asked about (the "
            "box's account)")
    live = True
    outputs = {"active": "yes/no", "channels": "list", "channel_logins": "list", "host": "text",
               "host_login": "text", "session_id": "text", "account": "text"}
    group = "Chat"

    async def run(self) -> dict[str, Any]:
        me = self._me()  # like the events' account: whose shared chat it is (his 12-01: a variable per channel)
        return {**await SharedChatLookup(self._helix).now(me.user_id), "account": me.login.casefold()}
