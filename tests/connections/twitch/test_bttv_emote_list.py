import unittest

import httpx

from streamer_toolbox.connections.twitch.boxes.bttv_emote_list import BttvEmoteList
from streamer_toolbox.core.widgets.emote_lookup import EmoteLookup

ANSWERS = {"/3/cached/emotes/global": [{"id": "g1", "code": "catJAM"}, {"id": "g2", "code": "Clap"}],
           "/3/cached/users/twitch/42": {"channelEmotes": [{"id": "b1", "code": "crazyLurk"}],
                                         "sharedEmotes": [{"id": "b2", "code": "Clap"}]}}


def picture(emote_id: str) -> str:
    return f"https://cdn.betterttv.net/emote/{emote_id}/3x"


class TestBttvEmoteList(unittest.IsolatedAsyncioTestCase):
    """His 11-23: asking BetterTTV is a box of its own, so Remembered value can sit in front of it."""

    def setUp(self) -> None:
        self.asked: list[str] = []
        self.down: set[str] = set()
        self.box = BttvEmoteList(EmoteLookup(httpx.MockTransport(self._answer)), lambda: "42")

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request.url.path)
        if request.url.path in self.down:
            raise httpx.ConnectError("not reachable")
        if request.url.path in ANSWERS:
            return httpx.Response(200, json=ANSWERS[request.url.path])
        return httpx.Response(404)

    async def _run(self, **fields) -> tuple[str, dict]:
        return [item async for item in await self.box.run(**fields)][0]

    async def test_your_channels_emotes_and_the_global_ones(self) -> None:
        port, given = await self._run()
        self.assertEqual("done", port)
        self.assertEqual({"catJAM": picture("g1"), "crazyLurk": picture("b1"), "Clap": picture("b2")},
                         given["emotes"])  # the channel's Clap wins over the global one

    async def test_another_channel_that_bttv_doesnt_know_has_the_global_ones(self) -> None:
        port, given = await self._run(channel="7")
        self.assertEqual(("done", {"catJAM", "Clap"}), (port, set(given["emotes"])))
        self.assertIn("/3/cached/users/twitch/7", self.asked)

    async def test_not_reached_is_its_own_way_out(self) -> None:
        """Otherwise Remembered value would keep "no emotes" for hours."""
        for part in ANSWERS:
            self.down = {part}
            self.assertEqual(("not_reached", {"emotes": {}}), await self._run())


if __name__ == "__main__":
    unittest.main()
