import asyncio
import time
import unittest

from streamer_toolbox.connections.bluetooth_heart_rate_connection import BluetoothHeartRateConnection
from streamer_toolbox.connections.heartrate.heart_rate import HeartRate
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.events.event_bus import EventBus
from tests.fakes.fake_heart_rate_strap import FakeHeartRateStrap


async def until(check, timeout: float = 3.0) -> None:
    end = time.monotonic() + timeout
    while not check():
        if time.monotonic() > end:
            raise AssertionError("timed out")
        await asyncio.sleep(0.01)


class TestBluetoothHeartRateConnection(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.events = EventBus()
        self.seen: list[dict] = []

        async def listen(kind: str, data: dict) -> None:
            if kind == "heartrate":
                self.seen.append(data)

        self.events.subscribe(listen)
        self.heart = HeartRate(self.events)
        self.strap = FakeHeartRateStrap()
        self.connection = BluetoothHeartRateConnection({"enabled": True, "name": "808"}, self.heart, self.strap,
                                                       retry_delay=0.05)

    async def asyncTearDown(self) -> None:
        await self.connection.stop()

    async def test_its_beats_become_the_heart_rate(self) -> None:
        await self.connection.start()
        await until(lambda: self.connection.status.ok)
        self.strap.send(bytes([0x06, 72]))
        self.strap.send(bytes([0x04, 0]))  # no skin contact: left out
        self.strap.send(bytes([0x06, 75]))
        await until(lambda: len(self.seen) == 2)
        self.assertEqual([72, 75], [s["bpm"] for s in self.seen])
        self.assertEqual("bluetooth_heart_rate", self.seen[0]["source"])
        self.assertEqual({"bpm": 75, "source": "bluetooth_heart_rate"}, await self.heart.get())
        self.assertIn(("Heart rate", "75 bpm"), self.connection.status.facts)

    async def test_taken_off_it_looks_again_by_itself(self) -> None:
        await self.connection.start()
        await until(lambda: self.connection.status.ok)
        self.strap.take_off()
        await until(lambda: self.connection.status.state is ConnectionState.ERROR)
        self.assertIn("went away", self.connection.status.detail)
        await until(lambda: self.strap.listens == 2 and self.connection.status.ok)

    async def test_a_lost_strap_goes_into_the_log(self) -> None:
        await self.connection.start()
        await until(lambda: self.connection.status.ok)
        self.strap.send(bytes([0x06, 72]))
        await until(lambda: len(self.seen) == 1)
        with self.assertLogs("streamer_toolbox.connections.bluetooth_heart_rate_connection", "WARNING") as logs:
            self.strap.take_off()
            await until(lambda: self.connection.status.state is ConnectionState.ERROR)
        self.assertIn("Coospo H808S (AA:BB) lost after", logs.output[0])
        self.assertIn("(last: 72 bpm): disconnected", logs.output[0])

    async def test_not_found_is_logged_once(self) -> None:
        self.strap.name = None
        with self.assertLogs("streamer_toolbox.connections.bluetooth_heart_rate_connection", "INFO") as logs:
            await self.connection.start()
            await until(lambda: self.strap.listens >= 3)
        self.assertEqual(1, sum("strap not reached" in line for line in logs.output))

    async def test_none_found_says_why_and_keeps_looking(self) -> None:
        self.strap.name = None
        await self.connection.start()
        await until(lambda: self.connection.status.state is ConnectionState.ERROR)
        self.assertIn("no heart rate strap", self.connection.status.detail)
        self.strap.name = "Coospo H808S (AA:BB)"
        await until(lambda: self.connection.status.ok)

    async def test_test_finds_it_without_connecting(self) -> None:
        status = await self.connection.test({"name": "808"})
        self.assertEqual((ConnectionState.CONNECTED, (("Strap", "Coospo H808S (AA:BB)"),)),
                         (status.state, status.facts))
        self.assertEqual(0, self.strap.listens)
        status = await self.connection.test({"name": "polar"})
        self.assertIn('with "polar" in its name', status.detail)

    async def test_stop_switches_it_off(self) -> None:
        await self.connection.start()
        await until(lambda: self.connection.status.ok)
        await self.connection.stop()
        self.assertIs(ConnectionState.OFF, self.connection.status.state)


if __name__ == "__main__":
    unittest.main()
