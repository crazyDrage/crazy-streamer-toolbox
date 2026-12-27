import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from streamer_toolbox.core.alerts.alert_item import AlertItem
from streamer_toolbox.core.alerts.alert_rule import AlertRule
from streamer_toolbox.core.alerts.alert_store import AlertStore, _old


class TestOldAlertItems(unittest.TestCase):
    """Alert files from before round 104 (a text, picture and sound of its own, pieces of its words) as items."""

    def test_pieces_in_the_stack_become_items_after_the_picture(self) -> None:
        rule = AlertRule.from_dict({"id": "x", "text": "{user} followed", "image": "C:/a.mp4", "sound": "C:/d.ogg",
                                    "pieces": [{"kind": "text"}, {"kind": "name", "color": "#ff0000"},
                                               {"kind": "text", "text": " "}]})
        self.assertEqual(rule.items, (AlertItem("sound", file="C:/d.ogg"), AlertItem("video", file="C:/a.mp4"),
                                      AlertItem("text", text="{user} followed"),
                                      AlertItem("text", text="{user}", color="#ff0000")))  # " " said nothing
        above = AlertRule.from_dict({"id": "x", "text": "hi", "image": "C:/a.png", "look": {"text_place": "above"}})
        self.assertEqual([i.kind for i in above.items], ["text", "picture"])

    def test_pieces_on_the_picture_keep_their_spot_on_the_canvas(self) -> None:
        """His resub card: the picture is 800 x 400, exactly 50 % of the screen high, its middle where he
        dragged it; a piece at 25 % / 50 % of the picture is that far into the picture's box on the canvas."""
        with tempfile.TemporaryDirectory() as folder:
            card = Path(folder) / "card.png"
            Image.new("RGB", (800, 400)).save(card)
            rule = AlertRule.from_dict({"id": "x", "image": str(card),
                                        "look": {"place": "free", "screen_x": 50, "screen_y": 50,
                                                 "picture_height": 50},
                                        "pieces": [{"kind": "name", "on_picture": True, "x": 25, "y": 50,
                                                    "align": "left", "width": 50},
                                                   {"kind": "message"}]})
        picture, message, name = rule.items
        # 540 high, 1080 wide, its middle in the middle of the screen; the message stacked below it moved it up
        self.assertEqual((picture.free, picture.size, picture.x), (True, 540.0, 50.0))
        top = (1080 - (540 + 26 * 1.3 + 6 + 12)) / 2
        self.assertAlmostEqual(picture.y, top / 1080 * 100, places=1)
        self.assertEqual((name.text, name.free, name.align), ("{user}", True, "left"))
        self.assertAlmostEqual(name.x, (960 - 540 + 270) / 1920 * 100, places=1)
        self.assertAlmostEqual(name.y, (top + 270) / 1080 * 100, places=1)
        self.assertAlmostEqual(name.width, 540 / 1920 * 100, places=1)  # half the picture's width
        self.assertEqual((message.text, message.free, message.size), ("{message}", False, 26.0))

    def test_files_where_each_kind_had_a_shown_switch_or_no_pieces(self) -> None:
        rule = _old("resub", {"parts": [{"key": "text", "shown": False},
                                        {"key": "name", "shown": True, "text": "{user}", "size": 28}]})
        self.assertEqual(rule.items, (AlertItem("text", text="{user}", size=28),
                                      AlertItem("text", text="{message}", size=26)))
        rule = _old("resub", {"on": True, "text": "{user} is back", "with_message": False})
        self.assertEqual(rule.items, (AlertItem("text", text="{user} is back"),))
        json.dumps(rule.to_dict())
        self.assertEqual(AlertRule.from_dict(rule.to_dict()), rule)
        self.assertNotIn("pieces", rule.to_dict())

    def test_the_old_file_is_kept_once(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "alerts.json"
            path.write_text(json.dumps({"alerts": [{"id": "follow", "text": "hi", "pieces": [{"kind": "text"}]}]}),
                            encoding="utf-8")
            store = AlertStore(path)
            self.assertEqual(store.get("follow").items, (AlertItem("text", text="hi"),))
            kept = path.with_name("alerts.before_round_104.json")
            self.assertIn('"pieces"', kept.read_text(encoding="utf-8"))
            store.save(store.get("follow"))
            AlertStore(path)
            self.assertIn('"pieces"', kept.read_text(encoding="utf-8"))  # not written over


if __name__ == "__main__":
    unittest.main()
