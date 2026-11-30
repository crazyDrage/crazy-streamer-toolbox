import asyncio

from streamer_toolbox.core.connections.connection_manager import ConnectionManager
from streamer_toolbox.core.interfaces.box import Box

CONNECTED, TIMED_OUT = "connected", "timed_out"


class WaitUntilConnected(Box):
    """His 11-22: "a box with is `wait until connected`, and has a timeout which can be set. default 15 seconds".
    After Start program: Start program → this → the boxes that need the program. Looks at the connection's status
    a few times a second (no requests), and every few seconds asks it to connect now (one keep_alive, what the
    toolbox does every 5 s anyway), so a program that just came up is connected without waiting for that round."""

    name = "wait_until_connected"
    label = "Wait until connected"
    help = "Waits until a connection is connected (e.g. after Start program), then goes on through 'connected'; " \
           "through 'timed out' when the time ran out first. Connected already: goes on at once. A connection " \
           "that is switched off never connects: the box fails and says so"
    group = "Wait"
    flow_only = True
    ports = (CONNECTED, TIMED_OUT)
    labels = {"connection": "Connection", "seconds": "Timeout (seconds)"}
    hints = {"connection": "Which connection to wait for",
             "seconds": "The longest it waits, e.g. 15. 0 = no limit"}

    def __init__(self, connections: ConnectionManager, look: float = 0.25, nudge: float = 2.0) -> None:
        self._connections = connections
        self._look = look    # seconds between two looks at the status
        self._nudge = nudge  # seconds between two "connect now"
        self.options = {"connection": self._choices}

    async def _choices(self) -> dict[str, str]:
        return {c.id: c.title for c in self._connections.all()}

    async def run(self, connection: str, seconds: float = 15.0) -> bool:
        known = {c.id: c for c in self._connections.all()}
        if connection not in known:
            raise ValueError(f"no connection is called {connection!r}")
        watched = known[connection]
        await self._connections.check(connection)  # SAMMI's green can be 5 s old: a program just closed isn't "up"
        if watched.status.ok:
            return True
        if not watched.settings.get("enabled"):
            raise ValueError(f"{watched.title} is switched off, so it never connects. Switch it on on its tab "
                             "under Connections")
        if self._connections.is_paused(connection):
            raise ValueError(f"{watched.title}'s plugin is switched off, so it never connects")
        loop = asyncio.get_running_loop()
        limit = float(seconds or 0)
        end = loop.time() + limit
        next_nudge = loop.time() + self._nudge
        while True:
            if loop.time() >= next_nudge:
                await self._connections.check(connection)
                next_nudge = loop.time() + self._nudge
            if watched.status.ok:
                return True
            if limit > 0 and loop.time() >= end:
                return False
            await asyncio.sleep(self._look if limit <= 0 else max(0.0, min(self._look, end - loop.time())))
