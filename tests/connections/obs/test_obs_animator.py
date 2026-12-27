import asyncio
import unittest

from streamer_toolbox.connections.obs.animation.fine_timer import FineTimer
from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from tests.fakes.fake_animation_clock import FakeAnimationClock


class TestObsAnimator(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.clock = FakeAnimationClock()
        self.timer = FineTimer()
        self.animator = ObsAnimator(fps=10, clock=self.clock, sleep=self.clock.sleep, timer=self.timer)
        self.sent: list[dict] = []

    async def send(self, values: dict) -> None:
        self.sent.append(values)

    async def test_frames_from_start_to_exact_end(self) -> None:
        done = await self.animator.animate("a", {"x": 0}, {"x": 100}, 1.0, "steady", self.send)
        self.assertTrue(done)
        self.assertEqual(len(self.sent), 11)  # 0, 0.1 ... 1.0 at 10 a second
        self.assertEqual(self.sent[0], {"x": 0})
        self.assertAlmostEqual(self.sent[5]["x"], 50)
        self.assertEqual(self.sent[-1], {"x": 100})
        self.assertEqual(self.animator.running(), 0)
        self.assertEqual(self.timer._held, 0)  # the fine timer is given back

    async def test_no_time_sets_it_at_once(self) -> None:
        await self.animator.animate("a", {"x": 0}, {"x": 7}, 0, "slow start and end", self.send)
        self.assertEqual(self.sent, [{"x": 7}])

    async def test_a_slow_answer_skips_frames_not_time(self) -> None:
        async def slow(values: dict) -> None:
            self.sent.append(values)
            self.clock.now += 0.25  # OBS takes a quarter second per answer
        await self.animator.animate("a", {"x": 0}, {"x": 100}, 1.0, "steady", slow)
        self.assertLessEqual(len(self.sent), 6)
        self.assertEqual(self.sent[-1], {"x": 100})

    async def test_shape_rounds_what_is_sent(self) -> None:
        await self.animator.animate("a", {"x": 0}, {"x": 10}, 0.3, "steady", self.send, shape=lambda _n, v: round(v))
        self.assertTrue(all(isinstance(v["x"], int) for v in self.sent))

    async def test_a_new_one_with_the_same_key_takes_over(self) -> None:
        first = asyncio.create_task(self.animator.animate("a", {"x": 0}, {"x": 100}, 1.0, "steady", self.send))
        while len(self.sent) < 3:
            await asyncio.sleep(0)
        second = await self.animator.animate("a", {"x": 20}, {"x": 0}, 0.2, "steady", self.send)
        self.assertFalse(await first)  # stopped, not an error
        self.assertTrue(all(wait > 0 for wait in self.clock.sleeps))  # never the same frame twice at once
        self.assertTrue(second)
        self.assertEqual(self.sent[-1], {"x": 0})
        self.assertNotIn({"x": 100}, self.sent)

    async def test_other_keys_run_side_by_side(self) -> None:
        await asyncio.gather(self.animator.animate("a", {"x": 0}, {"x": 1}, 0.5, "steady", self.send),
                             self.animator.animate("b", {"y": 0}, {"y": 1}, 0.5, "steady", self.send))
        self.assertIn({"x": 1}, self.sent)
        self.assertIn({"y": 1}, self.sent)

    async def test_without_wait_it_plays_on(self) -> None:
        self.assertTrue(await self.animator.animate("a", {"x": 0}, {"x": 1}, 0.5, "steady", self.send, wait=False))
        self.assertEqual(self.animator.running(), 1)
        while self.animator.running():
            await asyncio.sleep(0)
        self.assertEqual(self.sent[-1], {"x": 1})

    async def test_stopping_the_flow_stops_the_animation(self) -> None:
        task = asyncio.create_task(self.animator.animate("a", {"x": 0}, {"x": 100}, 1.0, "steady", self.send))
        while len(self.sent) < 2:
            await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0)
        self.assertEqual(self.animator.running(), 0)
        self.assertNotIn({"x": 100}, self.sent)

    async def test_refusals(self) -> None:
        with self.assertRaisesRegex(ValueError, "use one of"):
            await self.animator.animate("a", {"x": 0}, {"x": 1}, 1, "wobbly", self.send)
        with self.assertRaisesRegex(ValueError, "same values"):
            await self.animator.animate("a", {"x": 0}, {"y": 1}, 1, "steady", self.send)


if __name__ == "__main__":
    unittest.main()
