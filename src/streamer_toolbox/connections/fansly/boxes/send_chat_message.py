from typing import TYPE_CHECKING

from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.connections.fansly_connection import FanslyConnection


class SendChatMessage(Box):
    """His 12-11: "We need at least a `send message` box for fansly to be able to test it"."""

    name = "send_chat"
    label = "Send chat message"
    help = "Writes in your Fansly chat, as the Management Session claimed on the Fansly tab"
    group = "Chat"

    def __init__(self, fansly: "FanslyConnection") -> None:
        self._fansly = fansly

    async def run(self, message: str) -> None:
        return await self._fansly.send_chat(message)
