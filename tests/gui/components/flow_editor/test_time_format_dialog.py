import unittest
from datetime import datetime

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.system.boxes.date_and_time import DateAndTime
from streamer_toolbox.gui.components.flow_editor.time_format_dialog import PIECES, READY, shown


class TestTimeFormatDialog(unittest.TestCase):
    """What the builder's buttons and its Now line show; the window itself is checked with screenshots."""

    moment = datetime(2026, 12, 22, 21, 5, 9)

    def test_each_piece_shows_what_it_gives(self) -> None:
        codes = {code: shown(code, self.moment) for pieces in PIECES.values() for _, code in pieces
                 if code.startswith("%")}
        self.assertEqual((codes["%H"], codes["%I"], codes["%M"], codes["%S"], codes["%d"], codes["%m"],
                          codes["%Y"], codes["%y"]), ("21", "09", "05", "09", "22", "12", "2026", "26"))
        self.assertEqual(shown("%d.%m.%Y %H:%M", self.moment), "22.12.2026 21:05")
        self.assertTrue(all(shown(ready, self.moment) for ready in READY))

    def test_empty_gives_nothing(self) -> None:
        self.assertEqual(shown("", self.moment), "")

    def test_get_date_and_time_offers_the_builder_on_format(self) -> None:
        registry = ActionRegistry()
        name = registry.add_box(DateAndTime(), "time")
        self.assertEqual(registry.get(name).time_formats, ("format",))


if __name__ == "__main__":
    unittest.main()
