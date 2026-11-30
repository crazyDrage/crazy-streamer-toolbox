import asyncio
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.connections.twitch.ad_warning import AD_COMING, AdWarning
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.events.event_bus import EventBus
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_trigger import FlowTrigger
from streamer_toolbox.core.flows.flow_trigger_router import FlowTriggerRouter
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestAdWarning(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        actions = ActionRegistry()
        self.library = FlowLibrary(FlowStore(folder / "f"), FlowStore(folder / "t"),
                                   FlowRunner(actions, VariableStore(folder / "v.json")), actions)
        self.bus, self.seen = EventBus(), []

        async def record(kind, data):
            if kind == AD_COMING:
                self.seen.append(data)

        self.bus.subscribe(record)
        self.now, self.ad, self.length, self.broken = 0.0, None, 90, False  # "Twitch": when its next ad is
        self.asked = 0

        async def schedule():
            self.asked += 1
            if self.broken:
                raise RuntimeError("Twitch isn't connected")
            return {"next_in_seconds": round(self.ad - self.now) if self.ad is not None else 0,
                    "length_seconds": self.length}

        self.warning = AdWarning(self.library, self.bus, schedule, ask_every=60)

    async def asyncTearDown(self) -> None:
        self.tmp.cleanup()

    def _flow(self, name: str, minutes: str) -> None:
        self.library.save(Flow(name, name, triggers=(FlowTrigger(AD_COMING, {"minutes": minutes}),)))

    async def _at(self, now: float) -> list[dict]:
        self.now = now
        await self.warning.ask(now)
        self.warning.check(now)
        await self.bus.wait_idle()
        seen, self.seen = self.seen, []
        return seen

    async def test_warns_on_time_once_per_ad(self) -> None:
        self._flow("soon", "5")
        self._flow("last", "1")
        self.ad = 600
        self.assertEqual(await self._at(0), [])
        self.assertEqual(await self._at(299), [])  # 301 s left: not yet
        self.assertEqual(await self._at(300), [{"minutes": "5", "minutes_left": 5, "seconds_left": 300,
                                                "length": 90, "platform": "twitch"}])
        self.assertEqual(await self._at(301), [])  # once
        self.assertEqual([e["minutes"] for e in await self._at(540)], ["1"])
        self.assertEqual(await self._at(600), [])  # the ad began
        self.assertEqual(self.asked, 4)  # 0, 299, 540, 600: once a minute at most

    async def test_late_start_still_warns_and_a_snooze_warns_again(self) -> None:
        self._flow("soon", "5")
        self.ad = 120
        self.assertEqual([e["minutes_left"] for e in await self._at(0)], [2])  # started 2 minutes before
        self.assertEqual(await self._at(30), [])
        self.ad = 480  # snoozed: a new ad
        self.assertEqual(await self._at(60), [])
        self.assertEqual([e["seconds_left"] for e in await self._at(180)], [300])

    async def test_offline_or_no_flow_or_failing_sends_nothing(self) -> None:
        self.assertEqual(await self._at(0), [])
        self.assertEqual(self.asked, 0)  # no flow has the trigger: Twitch isn't asked
        self._flow("soon", "5")
        self._flow("odd", "soon")  # not a number: no lead
        self.assertEqual(await self._at(0), [])  # offline: Twitch names no next ad
        self.broken = True
        with self.assertLogs("streamer_toolbox.connections.twitch.ad_warning", "WARNING"):
            self.assertEqual(await self._at(60), [])
        self.assertEqual(self.warning.leads(), {"5"})
        self.broken, self.ad = False, 320
        self.assertEqual([e["minutes"] for e in await self._at(120)], ["5"])

    async def test_the_warning_starts_the_flow_with_that_many_minutes(self) -> None:
        self._flow("soon", "5")
        self._flow("last", "1")
        started = []
        router = FlowTriggerRouter(self.library, self.library._runner)
        router._run = lambda flow, *_: started.append(flow.name) or asyncio.sleep(0)
        self.ad = 300
        for event in await self._at(0):
            await router.handle(AD_COMING, event)
        self.assertEqual(started, ["soon"])
