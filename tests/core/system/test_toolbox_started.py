import asyncio
import unittest

from streamer_toolbox.core.app_version import APP_VERSION
from streamer_toolbox.core.events.event_bus import EventBus
from streamer_toolbox.core.system.start_once import StartOnce
from streamer_toolbox.core.system.toolbox_started import STARTED, ToolboxStarted


class TestToolboxStarted(unittest.IsolatedAsyncioTestCase):
    """His 12-01: a trigger "on startup", once, as the last step of the start."""

    async def test_fires_once_after_the_other_steps(self) -> None:
        events, seen, order = EventBus(), [], []

        async def heard(kind, data):
            seen.append((kind, data))

        events.subscribe(heard)
        work = StartOnce([lambda: order.append("connections"), ToolboxStarted(events).fire])
        await work.run()
        await work.run()  # the start runs once
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assertEqual(["connections"], order)
        self.assertEqual([(STARTED, {"version": APP_VERSION})], seen)


if __name__ == "__main__":
    unittest.main()
