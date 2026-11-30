import asyncio
from contextlib import suppress
from urllib.parse import urlsplit


class PortLook:
    """Looks whether a program still listens at a websocket address: opens the port and closes it again. No
    websocket is opened and not one byte is sent, so the program has nothing to react to (his 11-23 about Warudo:
    "make sure, that we [make] a connection which is not triggering something")."""

    def __init__(self, timeout: float = 3.0) -> None:
        self._timeout = timeout  # longer than the 2 s Windows takes to say a port is closed

    async def look(self, url: str) -> None:
        """Returns when something listens. OSError when nothing does, TimeoutError when there is no answer."""
        parts = urlsplit(url)
        port = parts.port or (443 if parts.scheme == "wss" else 80)
        _, writer = await asyncio.wait_for(asyncio.open_connection(parts.hostname, port), self._timeout)
        writer.close()
        with suppress(OSError):
            await writer.wait_closed()
