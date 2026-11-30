import asyncio
import logging
import math
import time
from collections.abc import Awaitable, Callable
from typing import Any

from streamer_toolbox.core.events.event_bus import EventBus
from streamer_toolbox.core.flows.flow_library import FlowLibrary

AD_COMING = "twitch.ad_coming"
log = logging.getLogger(__name__)


class AdWarning:
    """The trigger "Ad break coming soon": a flow with {kind = "twitch.ad_coming", minutes = "5"} starts 5 minutes
    before Twitch's next ad break (his Mix It Up sends "Ad is comming up in N minutes" that way; his 11-24 "not
    important. You can work on it"). Twitch only tells when the next ad comes (Next ad break), so this asks it
    once a minute, and only while a flow has the trigger; between asks a clock counts down, so the warning comes
    on time. A snoozed ad is a new one: it warns again. Offline Twitch names no next ad, so nothing fires.

    schedule: what Next ad break gives ({"next_in_seconds", "length_seconds", ...}; 0 seconds = none known)."""

    def __init__(self, library: FlowLibrary, events: EventBus, schedule: Callable[[], Awaitable[dict[str, Any]]],
                 ask_every: float = 60.0, tick: float = 1.0) -> None:
        self._library = library
        self._events = events
        self._schedule = schedule
        self._ask_every = ask_every
        self._tick = tick
        self._ad_at: float | None = None  # monotonic time of the next ad
        self._length = 0
        self._warned: set[str] = set()  # the leads already sent for this ad
        self._asked_at: float | None = None
        self._failing = False
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.get_running_loop().create_task(self._run())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    def leads(self) -> set[str]:
        """The minutes the flows' triggers ask for, as typed (the event carries the same text, so it matches)."""
        return {str(t.match.get("minutes", "")).strip() for f in self._library.all() for t in f.triggers
                if t.kind == AD_COMING and _minutes(str(t.match.get("minutes", ""))) is not None}

    def heard(self, now: float, answer: dict[str, Any]) -> None:
        """What Twitch said about the next ad, at monotonic time now."""
        try:
            seconds = float(answer.get("next_in_seconds") or 0)
        except (TypeError, ValueError):
            seconds = 0
        if seconds <= 0:
            self._ad_at = None
            return
        ad_at = now + seconds
        if self._ad_at is None or abs(ad_at - self._ad_at) > 60:  # another ad, or this one was snoozed
            self._warned = set()
        self._ad_at = ad_at
        self._length = int(answer.get("length_seconds") or 0)

    def check(self, now: float) -> None:
        """Sends the warnings that are due: lead minutes or less before the ad, each once per ad. One started
        late (the toolbox started, the first answer) still warns while the ad hasn't begun."""
        if self._ad_at is None or now >= self._ad_at:
            return
        left = self._ad_at - now
        for lead in sorted(self.leads() - self._warned, key=lambda text: _minutes(text) or 0):
            if left <= (_minutes(lead) or 0) * 60:
                self._warned.add(lead)
                self._events.publish(AD_COMING, {"minutes": lead, "minutes_left": math.ceil(left / 60),
                                                 "seconds_left": round(left), "length": self._length, "platform": "twitch"})

    async def ask(self, now: float) -> None:
        """Asks Twitch when it is time to (every ask_every seconds while a flow has the trigger)."""
        if not self.leads():
            self._asked_at = None
            return
        if self._asked_at is not None and now - self._asked_at < self._ask_every:
            return
        self._asked_at = now
        try:
            self.heard(now, await self._schedule())
            self._failing = False
        except Exception as error:  # not connected, no login: said once, until it works again
            if not self._failing:
                log.warning("Ad break coming soon: Twitch's ad schedule could not be read: %s", error)
            self._failing = True

    async def _run(self) -> None:
        while True:
            try:
                await self.ask(time.monotonic())
                self.check(time.monotonic())
            except Exception:
                log.exception("ad warning")
            await asyncio.sleep(self._tick)


def _minutes(text: str) -> float | None:
    try:
        minutes = float(text)
    except ValueError:
        return None
    return minutes if minutes > 0 else None
