import asyncio
import logging
from collections.abc import Callable
from typing import Any

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.interfaces.connection import Connection
from streamer_toolbox.core.connections.connection_status import ConnectionStatus

log = logging.getLogger(__name__)
STOP_LIMIT = 5.0  # seconds a connection gets to stop when the toolbox closes; one that takes longer is left


class ConnectionManager:
    """Starts every enabled connection with the toolbox, and applies GUI changes live (save + reconnect).
    While running it checks every few seconds, so a program started after the toolbox gets connected by itself."""

    def __init__(self, connections: list[Connection], writer: ConfigTableWriter, check_every: float = 5.0,
                 paused: Callable[[str], bool] = lambda connection_id: False, stop_limit: float = STOP_LIMIT) -> None:
        self._paused = paused  # a switched-off plugin's connection: not started, not kept alive (PluginPower)
        self._connections = {c.id: c for c in connections}
        self._writer = writer
        self._check_every = check_every
        self._stop_limit = stop_limit
        self._busy = {c.id: asyncio.Lock() for c in connections}  # a check never runs during a GUI restart
        self._watcher: asyncio.Task | None = None

    def all(self) -> list[Connection]:
        return list(self._connections.values())

    def get(self, connection_id: str) -> Connection:
        return self._connections[connection_id]

    def is_paused(self, connection_id: str) -> bool:
        return self._paused(connection_id)

    async def start_all(self) -> None:
        await asyncio.gather(*(self._start(c) for c in self.all()
                               if c.settings["enabled"] and not self._paused(c.id)))
        self._watcher = asyncio.create_task(self._watch())

    async def stop_all(self) -> None:
        if self._watcher is not None:
            self._watcher.cancel()
            await asyncio.gather(self._watcher, return_exceptions=True)
            self._watcher = None
        await asyncio.gather(*(self._stop(c) for c in self.all()))

    async def _stop(self, connection: Connection) -> None:
        """One connection's stop when the toolbox closes, with a time limit: one that never finished kept the
        toolbox, its window and its tray icon open (his 11-14 "it is stuck now")."""
        try:
            await asyncio.wait_for(connection.stop(), self._stop_limit)
        except TimeoutError:
            log.warning("connection %s didn't stop within %s s: closing without it", connection.id, self._stop_limit)
        except Exception as e:
            log.warning("connection %s: stop failed: %s: %s", connection.id, type(e).__name__, e)

    async def check_all(self) -> None:
        """One round of keep_alive for every switched-on connection (the watcher calls it every few seconds)."""
        await asyncio.gather(*(self._keep_alive(c) for c in self.all()
                               if c.settings["enabled"] and not self._paused(c.id)))

    async def check(self, connection_id: str) -> None:
        """One keep_alive for one connection now, if it is switched on (Wait until connected: it doesn't have to
        wait for the next round of check_all)."""
        connection = self.get(connection_id)
        if connection.settings["enabled"] and not self._paused(connection_id):
            await self._keep_alive(connection)

    async def pause(self, connection_id: str) -> None:
        """Stops it without switching it off (its plugin was switched off); resume starts it again."""
        async with self._busy[connection_id]:
            await self.get(connection_id).stop()

    async def resume(self, connection_id: str) -> None:
        connection = self.get(connection_id)
        async with self._busy[connection_id]:
            if connection.settings["enabled"]:
                await self._start(connection)

    async def connect(self, connection_id: str, typed: dict[str, Any]) -> ConnectionStatus:
        """Tests what was typed (empty fields keep the saved value). Only if that works: switch on, save,
        reconnect. A failed test changes nothing."""
        connection = self.get(connection_id)
        given = {k: v for k, v in typed.items() if v not in (None, "")}
        status = await connection.test({**connection.settings, **given, "enabled": True})
        if not status.ok:
            return status
        # what the test set itself stays (a login that came back as another account made that one the main one)
        settings = {**connection.settings, **given, "enabled": True}
        self._writer.save(connection.id, settings)
        await self._restart(connection, settings)
        return connection.status

    async def set_enabled(self, connection_id: str, enabled: bool) -> None:
        connection = self.get(connection_id)
        self._writer.save(connection.id, {"enabled": enabled})
        await self._restart(connection, {**connection.settings, "enabled": enabled})

    async def _restart(self, connection: Connection, settings: dict[str, Any]) -> None:
        async with self._busy[connection.id]:
            await connection.stop()
            connection.configure(settings)
            if settings["enabled"]:
                await self._start(connection)

    async def _watch(self) -> None:
        while True:
            await asyncio.sleep(self._check_every)
            await self.check_all()

    async def _keep_alive(self, connection: Connection) -> None:
        lock = self._busy[connection.id]
        if lock.locked():
            return
        async with lock:
            try:
                await connection.keep_alive()
            except Exception:  # keep_alive shouldn't raise; the watcher must keep going
                log.exception("%s: keep_alive failed", connection.id)

    @staticmethod
    async def _start(connection: Connection) -> None:
        try:
            await connection.start()
        except Exception:  # start() shouldn't raise; one broken connection mustn't stop the others
            log.exception("%s: start failed", connection.id)
