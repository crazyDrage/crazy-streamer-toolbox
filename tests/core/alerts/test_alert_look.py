import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from streamer_toolbox.core.alerts.alert_look import AlertLook
from streamer_toolbox.core.alerts.alert_store import AlertStore


class TestAlertLook(unittest.TestCase):
    def test_the_start_look_tells_the_overlay_nothing(self) -> None:
        self.assertEqual(AlertLook().to_dict(), {})
        self.assertEqual(AlertLook.from_dict(None), AlertLook())

    def test_only_what_differs_is_kept(self) -> None:
        look = AlertLook(animation_in="pop", accent_color=" #ffb347 ")
        saved = look.checked().to_dict()
        self.assertEqual(saved, {"animation_in": "pop", "accent_color": "#ffb347"})
        self.assertEqual(AlertLook.from_dict(saved), look.checked())

    def test_an_alert_dragged_to_its_own_spot(self) -> None:
        look = AlertLook(place="free", screen_x=82.5, screen_y=140).checked()  # out of the frame: may be
        self.assertEqual(look.to_dict(), {"place": "free", "screen_x": 82.5, "screen_y": 140.0})
        look = AlertLook(place="free", screen_x=-500, screen_y=900).checked()
        self.assertEqual((look.screen_x, look.screen_y), (-100.0, 200.0))
        self.assertEqual(AlertLook.from_dict(look.to_dict()), look)

    def test_wrong_values_fall_back_and_numbers_stay_in_range(self) -> None:
        look = AlertLook.from_dict({"text_place": "over", "animation_in": "explode", "animation_out": "pop",
                                    "place": 7, "text_size": "big", "picture_height": 0, "animation_seconds": 60,
                                    "text_x": 20})
        self.assertEqual((look.animation_in, look.animation_out, look.place),
                         ("fade", "fade", "top"))  # pop is only a way in
        self.assertEqual((look.text_size, look.animation_seconds), (44.0, 3.0))

    def test_its_own_steps_are_kept_and_bounded(self) -> None:
        from streamer_toolbox.core.alerts.animation_step import AnimationStep
        look = AlertLook(animation_in="custom", steps=(AnimationStep(x=-2000, seconds=0), AnimationStep(wait=1)))
        self.assertTrue(look.custom)
        self.assertEqual(look.to_dict()["steps"][0], {"x": -2000, "y": 0.0, "size": 100.0, "seconds": 0, "wait": 0.0})
        self.assertEqual(AlertLook.from_dict(look.to_dict()), look)
        odd = AlertLook.from_dict({"steps": [{"x": 99999, "size": -3, "seconds": "slow"}, "x"]})
        self.assertEqual(odd.steps, (AnimationStep(x=4000, size=0),))
        self.assertEqual(AlertLook.from_dict({"steps": "no"}).steps, ())

    def test_an_alerts_look_is_kept_with_its_rule_and_goes_out_with_the_alert(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "alerts.json"
            store = AlertStore(path)
            look = AlertLook(animation_in="slide_up")
            store.save(replace(store.get("follow"), look=look))
            again = AlertStore(path)
            self.assertEqual(again.get("follow").look, look)
            self.assertEqual(again.get("raid").look, AlertLook())
            self.assertEqual(again.get("follow").alert_for({"user": "Dragon"}).look, look)


if __name__ == "__main__":
    unittest.main()
