import json
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.upgrades.button_ids_upgrade import ButtonIdsUpgrade


class TestButtonIdsUpgrade(unittest.TestCase):
    """Settings version 13: every Live button gets an ID."""

    def test_buttons_of_a_deck_from_before_get_ids_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "live_deck.json"
            path.write_text(json.dumps({"pages": [
                {"name": "Main", "buttons": [{"label": "A", "action": "flow.a"}, {"label": "B", "action": "flow.b"}]},
                {"name": "Two", "buttons": [{"label": "C", "action": "flow.c", "id": "button_1"}]}]}),
                encoding="utf-8")
            upgrade = ButtonIdsUpgrade(DeckStore(path, lambda: []).give_ids)
            self.assertEqual(["2 Live buttons got an ID"], upgrade.run())
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(["button_2", "button_3", "button_1"],
                             [b["id"] for page in saved["pages"] for b in page["buttons"]])
            self.assertEqual([], upgrade.run())

    def test_no_deck_saved_yet_is_left_alone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "live_deck.json"
            self.assertEqual([], ButtonIdsUpgrade(DeckStore(path, lambda: []).give_ids).run())
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
