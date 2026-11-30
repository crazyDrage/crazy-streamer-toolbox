import asyncio
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.connections.boxes.wait_until_connected import WaitUntilConnected
from streamer_toolbox.core.connections.connection_manager import ConnectionManager
from tests.fakes.fake_connection import FakeConnection


class TestWaitUntilConnected(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.writer = ConfigTableWriter(Path(self._dir.name) / "toolbox.toml")

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _box(self, connection: FakeConnection, paused: bool = False) -> WaitUntilConnected:
        manager = ConnectionManager([connection], self.writer, paused=lambda connection_id: paused)
        return WaitUntilConnected(manager, look=0.01, nudge=0.02)

    async def test_connected_already_goes_on_at_once(self) -> None:
        connection = FakeConnection({"url": "good", "enabled": True})
        await connection.start()
        self.assertTrue(await self._box(connection).run("fake", 0.05))

    async def test_a_green_light_that_is_out_of_date_doesn_t_count(self) -> None:
        """SAMMI closed since the last round: the box looks first, so it doesn't go on to a closed program."""
        connection = FakeConnection({"url": "good", "enabled": True})
        await connection.start()
        connection.configure({**connection.settings, "url": ""})

        async def keep_alive() -> None:
            await connection.start()

        connection.keep_alive = keep_alive
        self.assertFalse(await self._box(connection).run("fake", 0.05))

    async def test_it_asks_to_connect_and_goes_on_when_the_program_is_up(self) -> None:
        """The program comes up while it waits (here: the address gets good): its keep_alive connects it."""
        connection = FakeConnection({"url": "", "enabled": True})

        async def keep_alive() -> None:
            await connection.start()

        connection.keep_alive = keep_alive
        waiting = asyncio.create_task(self._box(connection).run("fake", 5))
        await asyncio.sleep(0.05)
        self.assertFalse(waiting.done())
        connection.configure({**connection.settings, "url": "good"})
        self.assertTrue(await asyncio.wait_for(waiting, 1))
        self.assertIn("start", connection.calls)

    async def test_timed_out(self) -> None:
        connection = FakeConnection({"url": "", "enabled": True})
        loop = asyncio.get_running_loop()
        began = loop.time()
        self.assertFalse(await self._box(connection).run("fake", 0.1))
        self.assertLess(loop.time() - began, 0.5)

    async def test_switched_off_unknown_and_paused_say_so(self) -> None:
        with self.assertRaisesRegex(ValueError, "Fake is switched off"):
            await self._box(FakeConnection({"enabled": False})).run("fake", 5)
        with self.assertRaisesRegex(ValueError, "plugin is switched off"):
            await self._box(FakeConnection({"enabled": True}), paused=True).run("fake", 5)
        with self.assertRaisesRegex(ValueError, "no connection is called 'obs'"):
            await self._box(FakeConnection({"enabled": True})).run("obs", 5)

    async def test_the_box(self) -> None:
        box = self._box(FakeConnection())
        self.assertEqual(await box.options["connection"](), {"fake": "Fake"})
        self.assertEqual((box.ports, box.flow_only, box.group), (("connected", "timed_out"), True, "Wait"))


if __name__ == "__main__":
    unittest.main()
