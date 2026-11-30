import asyncio
import unittest

from streamer_toolbox.connections.twitch.eventsub_client import CLOSE_WAIT, EventSubClient
from tests.fakes.fake_eventsub_socket import FakeEventSubSocket


class TestEventSubClientClose(unittest.IsolatedAsyncioTestCase):
    async def test_a_stop_closes_the_line_without_waiting_long_for_twitch(self) -> None:
        """Twitch answers a close after about 5.2 s; the library's wait for it is shortened (CLOSE_WAIT), so the
        toolbox's stop stays under its 5 s limit."""
        sockets, asked = [], []
        welcomed = asyncio.Event()

        async def connect(url, **kwargs):
            asked.append(kwargs)
            sockets.append(FakeEventSubSocket())
            return sockets[-1]

        async def on_welcome(session_id: str) -> None:
            welcomed.set()

        async def on_event(kind, event) -> None:
            pass

        task = asyncio.create_task(EventSubClient(on_welcome, on_event, url="ws://fake", connect=connect).run())
        await asyncio.wait_for(welcomed.wait(), 5)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        self.assertEqual(asked, [{"close_timeout": CLOSE_WAIT}])
        self.assertLess(CLOSE_WAIT, 5)
        self.assertTrue(sockets[0].closed)
