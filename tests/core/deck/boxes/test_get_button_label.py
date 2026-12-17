import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.deck.boxes.get_button_label import GetButtonLabel
from streamer_toolbox.core.deck.boxes.set_button_label import SetButtonLabel
from streamer_toolbox.core.deck.deck import Deck
from streamer_toolbox.core.deck.deck_button import GO_TO_PAGE, DeckButton
from streamer_toolbox.core.deck.deck_page import DeckPage
from streamer_toolbox.core.deck.deck_store import DeckStore


class TestGetButtonLabel(unittest.IsolatedAsyncioTestCase):
    """His 12-13: "we need a box to the a button label, too"."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = DeckStore(Path(self.tmp.name) / "live_deck.json", lambda: [])
        self.store.save(Deck([DeckPage("Main", [DeckButton("Mic on", "flow.mic", id="mic"),
                                                DeckButton("Next", GO_TO_PAGE, {"page": "Main"}, id="next")])]))
        self.box = GetButtonLabel(self.store)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    async def test_it_gives_the_label_as_it_is_now(self) -> None:
        self.assertEqual("Mic on", await self.box.run(" mic "))
        await SetButtonLabel(self.store).run("mic", "Mic off")
        self.assertEqual("Mic off", await self.box.run("mic"))

    async def test_an_unknown_button_fails(self) -> None:
        with self.assertRaisesRegex(KeyError, "no button with the ID 'gone'"):
            await self.box.run("gone")

    async def test_its_list_has_page_buttons_too(self) -> None:
        self.assertEqual({"mic": "mic · Mic on", "next": "next · Next"}, await self.box.options["button"]())


if __name__ == "__main__":
    unittest.main()
