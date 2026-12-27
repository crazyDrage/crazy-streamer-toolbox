import asyncio
import unittest

from streamer_toolbox.core.flows.boxes.loop import SHORTEST_PAUSE, Loop


class TestLoopSteady(unittest.IsolatedAsyncioTestCase):
    """His 12-22: "how do you calculate the time between loops? ... will get out of sync". Rounds of 0.08 s with a
    0.2 s pause: steady keeps to 0, 0.2, 0.4; without it the round's time comes on top (0, 0.28, 0.56)."""

    async def starts(self, steady: bool, round_time: float = 0.08) -> list[float]:
        clock = asyncio.get_running_loop().time
        began, seen = clock(), []
        async for step in await Loop().run(rounds=3, pause=0.2, steady=steady):
            if step != "stopped":
                seen.append(clock() - began)
                await asyncio.sleep(round_time)  # the round's own boxes
        return seen

    async def test_steady_keeps_the_beat(self) -> None:
        # a slow CI runner wakes late, never early: early would be the bug, so only the lower side is tight
        for got, want in zip(await self.starts(True), (0, 0.2, 0.4)):
            self.assertGreaterEqual(got, want - 0.04)
            self.assertLess(got, want + 0.06)  # without steady: 0.28 / 0.56, so still caught

    async def test_without_it_the_round_comes_on_top(self) -> None:
        # real time: a busy PC only makes it later (that drift is the point), so only the lower side is tight
        for got, want in zip(await self.starts(False), (0, 0.28, 0.56)):
            self.assertGreaterEqual(got, want - 0.04)
            self.assertLess(got, want + 0.15)

    async def test_a_round_longer_than_two_beats_starts_the_beat_again(self) -> None:
        # measured from when each round really ended (12-27: a slow CI runner's late sleep failed absolute times):
        # the shortest pause (0.05), not 0 (a rush to catch up) and not a whole beat (0.2)
        clock = asyncio.get_running_loop().time
        starts, ends = [], []
        async for step in await Loop().run(rounds=3, pause=0.2, steady=True):
            if step != "stopped":
                starts.append(clock())
                await asyncio.sleep(0.45)
                ends.append(clock())
        for gap in (starts[1] - ends[0], starts[2] - ends[1]):
            self.assertGreaterEqual(gap, SHORTEST_PAUSE - 0.01)
            self.assertLess(gap, 0.15)


if __name__ == "__main__":
    unittest.main()
