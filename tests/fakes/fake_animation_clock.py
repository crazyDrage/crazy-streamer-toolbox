import asyncio


class FakeAnimationClock:
    """A clock for ObsAnimator: time only moves when the animator sleeps (or a test moves it), so frames are
    counted exactly. `answer` = how long each send takes, to test a slow OBS."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds
        await asyncio.sleep(0)
