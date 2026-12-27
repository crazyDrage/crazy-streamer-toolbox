import unittest
from datetime import datetime

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.system.boxes.wait_until_time import WaitUntilTime
from streamer_toolbox.core.system.time_actions import TimeActions


class TestWaitUntilTime(unittest.IsolatedAsyncioTestCase):
    """His 12-24: pick a time; start the stream 5 minutes before, an ad 4 minutes before, the scene at the time."""

    def setUp(self) -> None:
        self.now = datetime(2026, 12, 24, 19, 40, 0).timestamp()
        self.naps: list[float] = []

        async def sleep(seconds: float) -> None:
            self.naps.append(seconds)
            self.now += seconds

        self.box = WaitUntilTime(lambda: self.now, sleep)

    async def test_it_waits_until_the_minutes_before_the_time(self) -> None:
        result = await self.box.run("20:00", 5)
        self.assertEqual(result, {"time": "20:00", "at": "19:55", "waited": 900.0})
        self.assertEqual(datetime.fromtimestamp(self.now).strftime("%H:%M:%S"), "19:55:00")
        self.assertTrue(all(nap <= 5 for nap in self.naps))  # looks at the clock again and again

    async def test_at_the_time_itself_and_after_it(self) -> None:
        self.assertEqual((await self.box.run("19:45"))["at"], "19:45")
        self.assertEqual((await self.box.run("19:45", "-2"))["at"], "19:47")
        self.assertEqual((await self.box.run("19:50:30", ""))["time"], "19:50:30")

    async def test_minutes_before_already_passed_goes_on_at_once(self) -> None:
        result = await self.box.run("19:43", 5)  # 19:38 has passed, 19:43 not yet
        self.assertEqual((result["waited"], self.naps), (0, []))
        self.assertEqual(result["at"], "19:40")

    async def test_a_time_passed_today_is_tomorrows(self) -> None:
        result = await self.box.run("19:30", 0)
        self.assertEqual(result["waited"], 23 * 3600 + 50 * 60)
        self.assertEqual(datetime.fromtimestamp(self.now).day, 25)

    async def test_wrong_values_say_so(self) -> None:
        with self.assertRaisesRegex(ValueError, "not a time of day"):
            await self.box.run("soon")
        with self.assertRaisesRegex(ValueError, "Minutes before"):
            await self.box.run("20:00", "five")

    def test_it_is_a_time_box_with_a_clock_on_its_field(self) -> None:
        actions = ActionRegistry()
        TimeActions(lambda: self.now).add_to(actions)
        action = actions.get("time.wait_until")
        self.assertEqual((action.title, action.times, action.flow_only), ("Wait until a time", ("time",), True))


if __name__ == "__main__":
    unittest.main()
