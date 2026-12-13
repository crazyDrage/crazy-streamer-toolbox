import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.variables.variable_store import VariableStore


class TestVariableNames(unittest.TestCase):
    """His 12-11: a variable's name in texts, [Sub points]; each name belongs to one variable."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "variables"
        self.store = VariableStore(self.folder)
        self.store.set("twitch_sub_points", 12)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_a_name_is_kept_and_found_without_case(self) -> None:
        self.store.text_names.put("twitch_sub_points", "  Sub   points ")
        self.assertEqual(self.store.text_names.of("twitch_sub_points"), "Sub points")
        self.assertEqual(self.store.text_names.variable("SUB POINTS"), "twitch_sub_points")
        self.assertEqual(VariableStore(self.folder).text_names.of("twitch_sub_points"), "Sub points")  # in the file

    def test_one_name_one_variable(self) -> None:
        self.store.set("other", 1)
        self.store.text_names.put("twitch_sub_points", "Sub points")
        with self.assertRaises(ValueError):
            self.store.text_names.put("other", "sub points")
        with self.assertRaises(ValueError):
            self.store.text_names.put("other", "[x]")

    def test_rename_and_delete_take_the_name_along(self) -> None:
        self.store.text_names.put("twitch_sub_points", "Sub points")
        self.store.rename("twitch_sub_points", "sub_points")
        self.assertEqual(self.store.text_names.variable("Sub points"), "sub_points")
        self.store.delete("sub_points")
        self.assertEqual(self.store.text_names.all(), {})

    def test_empty_takes_it_away(self) -> None:
        self.store.text_names.put("twitch_sub_points", "Sub points")
        self.store.text_names.put("twitch_sub_points", "")
        self.assertEqual(self.store.text_names.variable("Sub points"), "")


if __name__ == "__main__":
    unittest.main()
