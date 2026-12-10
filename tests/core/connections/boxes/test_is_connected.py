import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.connections.boxes.is_connected import IsConnected
from streamer_toolbox.core.connections.connection_manager import ConnectionManager
from tests.fakes.fake_connection import FakeConnection


class TestIsConnected(unittest.IsolatedAsyncioTestCase):
    """His 12-09: "a box `Programs · is connected` like an if/else"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.writer = ConfigTableWriter(Path(self._dir.name) / "toolbox.toml")

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _box(self, connection: FakeConnection, paused: bool = False) -> IsConnected:
        return IsConnected(ConnectionManager([connection], self.writer, paused=lambda connection_id: paused))

    async def test_connected_goes_then(self) -> None:
        connection = FakeConnection({"url": "good", "enabled": True})
        await connection.start()
        self.assertTrue(await self._box(connection).run("fake"))

    async def test_not_connected_goes_else_without_waiting(self) -> None:
        self.assertFalse(await self._box(FakeConnection({"url": "", "enabled": True})).run("fake"))

    async def test_a_green_light_that_is_out_of_date_doesn_t_count(self) -> None:
        connection = FakeConnection({"url": "good", "enabled": True})
        await connection.start()
        connection.configure({**connection.settings, "url": ""})

        async def keep_alive() -> None:
            await connection.start()

        connection.keep_alive = keep_alive
        self.assertFalse(await self._box(connection).run("fake"))

    async def test_switched_off_goes_else(self) -> None:
        connection = FakeConnection({"url": "good", "enabled": True})
        await connection.start()
        self.assertFalse(await self._box(connection, paused=True).run("fake"))
        connection.configure({**connection.settings, "enabled": False})
        self.assertFalse(await self._box(connection).run("fake"))

    async def test_an_unknown_connection_fails(self) -> None:
        with self.assertRaises(ValueError):
            await self._box(FakeConnection({"enabled": True})).run("nope")
