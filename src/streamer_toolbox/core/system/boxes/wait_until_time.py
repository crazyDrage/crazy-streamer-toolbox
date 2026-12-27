import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any

from streamer_toolbox.core.data.box_value import to_number
from streamer_toolbox.core.system.boxes.time_box import TimeBox
from streamer_toolbox.core.values.time_of_day import parse_time_of_day

LONGEST_NAP = 5.0  # seconds between two looks at the clock: a changed PC clock is noticed soon


class WaitUntilTime(TimeBox):
    """His 12-24: "a button to choose a time, calculate 5 minutes before that time and start stream, start an 3 min
    AD 4 minutes before that time, switch to a OBS scene at start time". One box per moment, wired side by side
    from the Start box: each waits for its own minutes before."""

    name = "wait_until"
    label = "Wait until a time"
    help = "Waits until a time of day (e.g. 20:00), or some minutes before it, then goes on. A time that has " \
           "passed today is tomorrow's; when only the minutes before have passed, it goes on at once"
    group = "Time"
    flow_only = True  # it waits: in a flow, like Wait
    times = ("time",)
    outputs = {"time": "text", "at": "text", "waited": "number"}
    labels = {"minutes_before": "Minutes before"}
    hints = {"time": "e.g. 20:00, or a Time input of the flow (${box.input.start_at})",
             "minutes_before": "e.g. 5 = at 19:55 for 20:00. 0 = at the time itself; -2 = 2 minutes after it"}

    def __init__(self, clock: Callable[[], float] = time.time,
                 sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep) -> None:
        super().__init__(clock)
        self._sleep = sleep

    async def run(self, time: str = "", minutes_before: float = 0) -> dict[str, Any]:  # noqa: A002 (the field)
        """time = the time asked for (20:00), at = when it went on (19:55), waited = seconds it waited."""
        hour, minute, second = parse_time_of_day(time)
        before = to_number(minutes_before if str(minutes_before).strip() else 0)
        if before is None:
            raise ValueError(f"Minutes before: {minutes_before!r} isn't a number")
        start = self._clock()
        now = datetime.fromtimestamp(start)
        target = now.replace(hour=hour, minute=minute, second=second, microsecond=0)
        if target < now.replace(microsecond=0):  # passed today: tomorrow's
            target += timedelta(days=1)
        moment = (target - timedelta(minutes=before)).timestamp()
        while (left := moment - self._clock()) > 0:
            await self._sleep(min(left, LONGEST_NAP))
        went = datetime.fromtimestamp(max(moment, start))
        return {"time": target.strftime("%H:%M:%S" if second else "%H:%M"),
                "at": went.strftime("%H:%M:%S" if went.second else "%H:%M"),
                "waited": round(max(self._clock() - start, 0), 1)}
