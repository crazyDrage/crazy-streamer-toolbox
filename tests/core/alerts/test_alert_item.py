import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from streamer_toolbox.core.alerts.alert import Alert
from streamer_toolbox.core.alerts.alert_input import AlertInput
from streamer_toolbox.core.alerts.alert_item import AlertItem
from streamer_toolbox.core.alerts.alert_queue import AlertQueue
from streamer_toolbox.core.alerts.alert_rule import AlertRule
from streamer_toolbox.core.alerts.alert_store import AlertStore

RESUB = {"user": "Kit", "tier": 1, "months": 7, "message": "still here"}


class TestAlertItem(unittest.TestCase):
    """His round 104: an alert is a list of items, each a sound, video, picture / gif or text."""

    def setUp(self) -> None:
        self.rule = AlertRule.starter("resub")

    def _shown(self, rule: AlertRule, data: dict = RESUB) -> list[tuple[str, str]]:
        return [(view["kind"], view["text"] or view["file"]) for view in rule.alert_for(data).items]

    def test_an_alert_starts_with_a_picture_a_sound_and_its_text(self) -> None:
        self.assertEqual(AlertRule.starter("follow").items, (AlertItem("picture"), AlertItem("sound"),
                                                             AlertItem("text", text="{user} just followed!")))
        self.assertEqual([i.kind for i in self.rule.items], ["picture", "sound", "text", "text"])  # + message
        # the empty picture and sound show nothing until they get a file
        self.assertEqual(self._shown(self.rule), [("text", "Kit subscribed for 7 months!"), ("text", "still here")])
        self.assertEqual(self._shown(self.rule, {**RESUB, "message": ""}), [("text", "Kit subscribed for 7 months!")])

    def test_items_are_added_taken_away_and_moved(self) -> None:
        rule = replace(self.rule, items=(AlertItem("text", text="a"), AlertItem("text", text="b"),
                                         AlertItem("text", text="c")))
        self.assertEqual([t for _, t in self._shown(rule.moved_item(0, 2))], ["b", "c", "a"])
        self.assertEqual([t for _, t in self._shown(rule.moved_item(2, 0))], ["c", "a", "b"])
        self.assertIs(rule.moved_item(0, 3), rule)  # out of the list: stays
        rule = rule.add_item(AlertItem("text", text="{user}")).without_item(1)
        self.assertEqual([t for _, t in self._shown(rule)], ["a", "c", "Kit"])
        self.assertEqual(self._shown(replace(rule, items=())), [])

    def test_a_free_item_keeps_its_spot_and_the_list_keeps_its_place(self) -> None:
        rule = replace(self.rule, items=(AlertItem("picture", file="C:/card.png", free=True, x=50, y=10, size=600),
                                         AlertItem("text", text="{user}", free=True, x=33, y=53, align="left",
                                                   width=20, size=30, font="Comic Sans MS", outline_width=3,
                                                   outline_color="#000000")))
        views = rule.alert_for(RESUB).items
        self.assertEqual([(v["index"], v["free"], v["x"], v["y"]) for v in views],
                         [(0, True, 50, 10), (1, True, 33, 53)])
        self.assertEqual((views[1]["text"], views[1]["align"], views[1]["font"], views[1]["outline_width"]),
                         ("Kit", "left", "Comic Sans MS", 3))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "alerts.json"
            AlertStore(path).save(rule)
            self.assertEqual(AlertStore(path).get("resub"), rule)
            self.assertNotIn("alerts.before_round_104.json", [f.name for f in Path(folder).iterdir()])

    def test_a_locked_item_says_so_in_the_file_and_to_the_overlay(self) -> None:
        item = AlertItem("picture", free=True, locked=True)
        self.assertEqual(item.to_dict(), {"kind": "picture", "free": True, "locked": True})
        self.assertTrue(AlertItem.from_dict(item.to_dict()).locked)
        self.assertTrue(item.view(0, "", "")["locked"])
        self.assertNotIn("locked", AlertItem("picture").to_dict())

    def test_wrong_values_fall_back_and_numbers_stay_in_range(self) -> None:
        item = AlertItem.from_dict({"kind": "text", "x": 900, "y": "top", "width": -5, "align": "justify",
                                    "lines": 999, "volume": 3, "outline_width": "thick"})
        self.assertEqual((item.x, item.y, item.width, item.align, item.lines, item.volume, item.outline_width),
                         (200.0, 50.0, 0.0, "center", 50, 1.0, 0.0))
        self.assertEqual(AlertItem.from_dict({"kind": "text", "text": "  hi "}).text, "  hi ")  # its spaces stay
        self.assertEqual(AlertItem("text", text="hi").to_dict(), {"kind": "text", "text": "hi"})  # short file
        rule = AlertRule.from_dict({"id": "x", "items": [{"kind": "text"}, {"kind": "nope"}, "text"]})
        self.assertEqual(rule.items, (AlertItem("text"),))

    def test_a_picture_or_sound_input_fills_an_item_without_a_file(self) -> None:
        rule = AlertRule("lizard", inputs=(AlertInput("gif", "picture"), AlertInput("ding", "sound")),
                         items=(AlertItem("picture"), AlertItem("sound"), AlertItem("picture", file="{gif}")))
        self.assertEqual(self._shown(rule, {"gif": '"C:\\gifs\\lizard.gif"', "ding": "C:/ding.ogg"}),
                         [("picture", "C:\\gifs\\lizard.gif"), ("sound", "C:/ding.ogg"),
                          ("picture", "C:\\gifs\\lizard.gif")])
        self.assertEqual(self._shown(rule, {}), [])  # nothing given: nothing shown

    def test_a_bigger_alert_changes_the_first_text_picture_and_sound(self) -> None:
        from streamer_toolbox.core.alerts.alert_variation import AlertVariation
        rule = replace(self.rule, items=(AlertItem("text", text="{user}"), AlertItem("picture", file="C:/small.png")),
                       variations=(AlertVariation(12, "{user} x{months}!", "C:/big.png", "C:/fanfare.ogg"),))
        self.assertEqual(self._shown(rule, {**RESUB, "months": 24}),
                         [("sound", "C:/fanfare.ogg"), ("text", "Kit x24!"), ("picture", "C:/big.png")])
        self.assertEqual(self._shown(rule), [("text", "Kit"), ("picture", "C:/small.png")])

    def test_the_overlay_gets_the_items_with_random_file_names_and_the_box_still_works(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            gif, clip = Path(folder) / "hat.GIF", Path(folder) / "clap.mp4"
            gif.write_bytes(b"GIF89a")
            clip.write_bytes(b"")
            rule = replace(self.rule, items=(AlertItem("picture", file=str(gif), free=True, size=200),
                                             AlertItem("video", file=str(clip), volume=0.5),
                                             AlertItem("text", text="{user}")))
            payload = AlertQueue().payload(rule.alert_for(RESUB))
            files = [i["file"] for i in payload["items"][:2]]
            self.assertTrue(all(f.startswith("/overlay/file/") for f in files) and files[0].endswith(".gif"))
            self.assertEqual([i.get("video") for i in payload["items"]], [False, True, None])
            self.assertEqual((payload["items"][0]["size"], payload["items"][1]["volume"]), (200, 0.5))
            self.assertNotIn(folder, str(payload))
            gif.unlink()
            with self.assertRaisesRegex(FileNotFoundError, "picture item"):
                AlertQueue().payload(rule.alert_for(RESUB))
        self.assertEqual(AlertQueue().payload(self.rule.alert_for(RESUB))["rule"], "resub")  # a widget's Alert piece
        plain = AlertQueue().payload(Alert("hi", message="there"))  # the Show alert box: a text and a message
        self.assertEqual([(i["kind"], i["text"], i.get("size")) for i in plain["items"]],
                         [("text", "hi", None), ("text", "there", 26)])


if __name__ == "__main__":
    unittest.main()
