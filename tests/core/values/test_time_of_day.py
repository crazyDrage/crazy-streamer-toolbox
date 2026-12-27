import unittest

from streamer_toolbox.core.values.time_of_day import parse_time_of_day, time_of_day_text
from streamer_toolbox.core.values.value_kinds import ValueKinds


class TestTimeOfDay(unittest.TestCase):
    """His 12-24: "we need an input type `time`"."""

    def test_times_as_typed(self) -> None:
        for typed, wanted in (("20:00", (20, 0, 0)), (" 8:05 ", (8, 5, 0)), ("20:00:30", (20, 0, 30)),
                              ("20.15", (20, 15, 0)), ("0:00", (0, 0, 0)), ("23:59:59", (23, 59, 59))):
            self.assertEqual(parse_time_of_day(typed), wanted, typed)
        self.assertEqual(time_of_day_text("8:05"), "08:05")
        self.assertEqual(time_of_day_text("20:00:30"), "20:00:30")

    def test_what_isnt_a_time_says_so(self) -> None:
        for typed in ("24:00", "20:60", "20", "8pm", "20:5", "x"):
            with self.assertRaisesRegex(ValueError, "not a time of day like 20:00", msg=typed):
                parse_time_of_day(typed)
        with self.assertRaisesRegex(ValueError, "empty"):
            parse_time_of_day("")

    def test_the_kind_time_has_a_clock_and_keeps_20_00(self) -> None:
        kind = ValueKinds().get("time")
        self.assertEqual((kind.title, kind.extra), ("Time", "times"))
        self.assertEqual(kind.sent("9:30"), "09:30")
        with self.assertRaises(ValueError):
            kind.sent("soon")


if __name__ == "__main__":
    unittest.main()
