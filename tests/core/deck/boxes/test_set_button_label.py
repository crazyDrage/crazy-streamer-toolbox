import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.deck.boxes.set_button_label import SetButtonLabel
from streamer_toolbox.core.deck.deck import Deck
from streamer_toolbox.core.deck.deck_button import GO_TO_PAGE, DeckButton
from streamer_toolbox.core.deck.deck_page import DeckPage
from streamer_toolbox.core.deck.deck_store import DeckStore


class TestSetButtonLabel(unittest.IsolatedAsyncioTestCase):
    """His 12-10: "We need a box for the button name to change, too"."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = DeckStore(Path(self.tmp.name) / "live_deck.json", lambda: [])
        self.store.save(Deck([DeckPage("Main", [DeckButton("Mic on", "flow.mic", id="mic"),
                                                DeckButton("Next", GO_TO_PAGE, {"page": "Main"}, id="next")])]))
        self.box = SetButtonLabel(self.store)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    async def test_the_label_changes_and_stays(self) -> None:
        version = self.store.version
        self.assertEqual("Mic off", await self.box.run(" mic ", " Mic off "))
        self.assertEqual("Mic off", self.store.load().button("mic").label)
        self.assertGreater(self.store.version, version)  # open Live pages draw again

    async def test_empty_label_or_unknown_button_fails(self) -> None:
        with self.assertRaisesRegex(ValueError, "empty"):
            await self.box.run("mic", "  ")
        with self.assertRaisesRegex(KeyError, "no button with the ID 'gone'"):
            await self.box.run("gone", "x")
        self.assertEqual("Mic on", self.store.load().button("mic").label)

    async def test_its_list_has_page_buttons_too(self) -> None:
        self.assertEqual({"mic": "mic · Mic on", "next": "next · Next"}, await self.box.options["button"]())


if __name__ == "__main__":
    unittest.main()
