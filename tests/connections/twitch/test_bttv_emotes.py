import unittest

from streamer_toolbox.connections.twitch.boxes.bttv_emotes import BttvEmotes
from streamer_toolbox.core.actions.action_registry import ActionRegistry

KNOWN = {"catJAM": "https://cdn.betterttv.net/emote/g1/3x", "crazyLurk": "https://cdn.betterttv.net/emote/b1/3x"}


class TestBttvEmotes(unittest.IsolatedAsyncioTestCase):
    """His 11-16: a dictionary of its own; his 11-23: it asks nobody, the list comes in by a wire."""

    def setUp(self) -> None:
        self.actions = ActionRegistry()
        self.actions.add_box(BttvEmotes(), "twitch")

    async def _run(self, **fields) -> dict:
        return (await self.actions.run("twitch.bttv_emotes", **fields))["emoji_dict"]

    async def test_the_words_of_the_message_that_are_in_the_list(self) -> None:
        self.assertEqual(KNOWN, await self._run(message="catJAM crazyLurk catjam Kappa catJAM", emotes=KNOWN))

    async def test_no_message_or_no_list_is_an_empty_dictionary(self) -> None:
        self.assertEqual({}, await self._run(message="", emotes=KNOWN))
        for nothing in (None, "", [], "catJAM"):  # BetterTTV wasn't reached: the Remembered value is empty
            self.assertEqual({}, await self._run(message="catJAM", emotes=nothing))


if __name__ == "__main__":
    unittest.main()
