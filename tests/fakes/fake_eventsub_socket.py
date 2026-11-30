import asyncio
import json

WELCOME = json.dumps({"metadata": {"message_type": "session_welcome"},
                      "payload": {"session": {"id": "s1", "keepalive_timeout_seconds": 10}}})


class FakeEventSubSocket:
    """A line to Twitch's EventSub that says hello, then stays quiet; remembers being closed."""

    def __init__(self) -> None:
        self.closed = False
        self._sent_welcome = False

    async def recv(self) -> str:
        if not self._sent_welcome:
            self._sent_welcome = True
            return WELCOME
        await asyncio.Event().wait()  # quiet line

    async def close(self) -> None:
        self.closed = True
