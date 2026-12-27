import asyncio
import unittest

from streamer_toolbox.core.flows.boxes.loop import Loop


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
        for got, want in zip(await self.starts(True), (0, 0.2, 0.4)):
            self.assertAlmostEqual(got, want, delta=0.04)

    async def test_without_it_the_round_comes_on_top(self) -> None:
        # real time: a busy PC only makes it later (that drift is the point), so only the lower side is tight
        for got, want in zip(await self.starts(False), (0, 0.28, 0.56)):
            self.assertGreaterEqual(got, want - 0.04)
            self.assertLess(got, want + 0.15)

    async def test_a_round_longer_than_two_beats_starts_the_beat_again(self) -> None:
        got = await self.starts(True, round_time=0.45)
        self.assertAlmostEqual(got[1], 0.5, delta=0.04)  # 0.45 + the shortest pause, no rush to catch up
        self.assertAlmostEqual(got[2], 1.0, delta=0.06)


if __name__ == "__main__":
    unittest.main()
