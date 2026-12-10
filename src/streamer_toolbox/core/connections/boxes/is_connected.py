from streamer_toolbox.core.connections.connection_manager import ConnectionManager
from streamer_toolbox.core.interfaces.box import Box


class IsConnected(Box):
    """His 12-09: "We need a box `Programs · is connected` like an if/else". Goes on through 'then' when the
    connection is connected right now, else 'else'; never waits (that is Wait until connected). It looks first
    (one keep_alive, like Wait until connected), so a program closed since the last round isn't counted as up. A
    connection switched off (or its plugin) goes 'else' too: it isn't connected."""

    name = "is_connected"
    label = "Is connected"
    help = "Goes on through 'then' if a connection (OBS, VTube Studio, SAMMI, ...) is connected right now, else " \
           "'else'. Doesn't wait: Wait until connected does"
    group = "Programs"
    flow_only = True
    ports = ("then", "else")
    labels = {"connection": "Connection"}
    hints = {"connection": "Which connection to look at"}

    def __init__(self, connections: ConnectionManager) -> None:
        self._connections = connections
        self.options = {"connection": self._choices}

    async def _choices(self) -> dict[str, str]:
        return {c.id: c.title for c in self._connections.all()}

    async def run(self, connection: str) -> bool:
        known = {c.id: c for c in self._connections.all()}
        if connection not in known:
            raise ValueError(f"no connection is called {connection!r}")
        watched = known[connection]
        if not watched.settings.get("enabled") or self._connections.is_paused(connection):
            return False
        await self._connections.check(connection)
        return bool(watched.status.ok)
