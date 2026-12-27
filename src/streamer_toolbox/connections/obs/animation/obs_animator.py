import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Hashable

from streamer_toolbox.connections.obs.animation.fine_timer import FineTimer
from streamer_toolbox.connections.obs.animation.smooth import Smooth

log = logging.getLogger(__name__)

Send = Callable[[dict[str, float]], Awaitable[None]]


class ObsAnimator:
    """Plays animations: from start values to end values over some seconds, sending the values in between up to
    60 times a second (SAMMI's limit too). The last send is exactly the end values.

    Each animation has a key (which source and what of it, e.g. its position): a new one with the same key stops
    the one running, from where it got to, like OBS's Move plugin. Different keys run side by side (move and crop
    at once, or ten sources sliding together)."""

    def __init__(self, fps: float = 60.0, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep, timer: FineTimer | None = None) -> None:
        self._frame = 1.0 / fps
        self._clock = clock
        self._sleep = sleep
        self._timer = timer or FineTimer()
        self._running: dict[Hashable, asyncio.Task] = {}

    def running(self) -> int:
        return len(self._running)

    async def animate(self, key: Hashable, start: dict[str, float], end: dict[str, float], seconds: float,
                      smooth: str, send: Send, wait: bool = True,
                      shape: Callable[[str, float], float] | None = None) -> bool:
        """True when it played to the end (or was only started, wait off); False when a newer animation with the
        same key took over before. shape(name, value) can round a value before it is sent (crop is whole pixels)."""
        Smooth.at(smooth, 0)  # an unknown name stops here, not in the background
        if set(start) != set(end):
            raise ValueError(f"start and end need the same values: {sorted(start)} / {sorted(end)}")
        seconds = max(float(seconds), 0.0)
        older = self._running.get(key)
        if older is not None:
            older.cancel()
        task = asyncio.create_task(self._play(start, end, seconds, smooth, send, shape))
        self._running[key] = task
        task.add_done_callback(lambda done: self._finished(key, done))
        if not wait:
            return True
        try:
            await task
        except asyncio.CancelledError:
            me = asyncio.current_task()
            if task.cancelled() and (me is None or me.cancelling() == 0):
                return False  # a newer one took over: not a failure of this box
            raise
        return True

    async def _play(self, start: dict[str, float], end: dict[str, float], seconds: float, smooth: str, send: Send,
                    shape: Callable[[str, float], float] | None) -> None:
        self._timer.hold()
        try:
            began = self._clock()
            while True:
                gone = self._clock() - began
                part = 1.0 if seconds <= 0 or gone >= seconds else gone / seconds
                eased = Smooth.at(smooth, part)
                values = {name: start[name] + (end[name] - start[name]) * eased for name in start}
                if part >= 1.0:
                    values = dict(end)  # exactly the end, no rounding left over
                if shape is not None:
                    values = {name: shape(name, value) for name, value in values.items()}
                await send(values)
                if part >= 1.0:
                    return
                # the next frame's time after now: a slow answer skips frames, not time. The small margin keeps
                # rounding (0.1 * 3 = 0.30000000000000004) from making "next" = now, which would send twice
                frames = int((self._clock() - began) / self._frame + 1e-6) + 1
                await self._sleep(max(began + frames * self._frame - self._clock(), self._frame / 100))
        finally:
            self._timer.release()

    def _finished(self, key: Hashable, task: asyncio.Task) -> None:
        if self._running.get(key) is task:
            del self._running[key]
        if not task.cancelled() and task.exception() is not None:
            log.warning("OBS animation stopped: %s", task.exception())
