import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.deck.boxes.get_button_value import GetButtonValue
from streamer_toolbox.core.deck.boxes.set_button_value import SetButtonValue
from streamer_toolbox.core.deck.deck import Deck
from streamer_toolbox.core.deck.deck_button import GO_TO_PAGE, DeckButton
from streamer_toolbox.core.deck.deck_page import DeckPage
from streamer_toolbox.core.deck.deck_store import DeckStore


class TestButtonValueBoxes(unittest.IsolatedAsyncioTestCase):
    """His 12-09: a flow whose button's "Values it sends" is empty checks that and fills it in the first time."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = DeckStore(Path(self.tmp.name) / "live_deck.json", lambda: [])
        self.store.save(Deck([DeckPage("Main", [DeckButton("Clip", "flow.clip", id="clip"),
                                                DeckButton("Next", GO_TO_PAGE, {"page": "Main"})])]))
        self.actions = ActionRegistry()

        async def clip(scene: str, seconds: int = 30):
            return scene

        self.actions.add("flow.clip", clip)
        self.set = SetButtonValue(self.store, self.actions)
        self.get = GetButtonValue(self.store, self.actions)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    async def test_empty_first_then_set_and_kept_in_the_deck(self) -> None:
        self.assertEqual("none yet", await self.get.run("clip", "scene", "none yet"))
        self.assertEqual({"scene": "Gaming"}, await self.set.run("clip ", "scene", "Gaming"))
        self.assertEqual("Gaming", await self.get.run("clip", "scene"))
        self.assertEqual({"scene": "Gaming"}, self.store.load().button("clip").params)

    async def test_a_name_the_button_does_not_send_or_an_unknown_button_fails(self) -> None:
        with self.assertRaisesRegex(ValueError, "sends no 'colour'; it has: scene, seconds"):
            await self.set.run("clip", "colour", "red")
        with self.assertRaisesRegex(KeyError, "no button with the ID 'gone'"):
            await self.get.run("gone", "scene")
        self.assertEqual({}, self.store.load().button("clip").params)

    async def test_the_lists(self) -> None:
        self.assertEqual({"clip": "clip · Clip"}, await self.set.options["button"]())
        self.assertEqual(["scene", "seconds"], await self.get.options["name"]("clip"))
        self.assertEqual([], await self.get.options["name"]("${box.start.id}"))


if __name__ == "__main__":
    unittest.main()
