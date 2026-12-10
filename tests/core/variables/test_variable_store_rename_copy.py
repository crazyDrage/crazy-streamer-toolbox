import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.variables.variable_store import VariableStore


class TestVariableStoreRenameCopy(unittest.TestCase):
    """His 12-09: the Variables tab needs move to group, duplicate and rename."""

    def test_rename_takes_the_value_the_file_and_the_group_along(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "variables"
            store = VariableStore(folder)
            store.set("spot", {"x": 0.5})
            store.groups.put("spot", "positions")
            store.rename("spot", "home")
            again = VariableStore(folder)
            self.assertEqual({"home": {"x": 0.5}}, again.all())
            self.assertEqual("positions", again.groups.of("home"))
            self.assertEqual("", again.groups.of("spot"))

    def test_rename_to_another_case_of_the_same_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "variables"
            store = VariableStore(folder)
            store.set("count", 3)
            store.rename("count", "Count")
            self.assertEqual(["Count.json"], [file.name for file in folder.iterdir()])
            self.assertEqual({"Count": 3}, VariableStore(folder).all())

    def test_rename_refuses_a_taken_or_bad_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = VariableStore(Path(tmp) / "variables")
            store.set("a", 1)
            store.set("b", 2)
            with self.assertRaisesRegex(ValueError, "already"):
                store.rename("a", "b")
            with self.assertRaisesRegex(ValueError, "already"):
                store.rename("a", "B")
            with self.assertRaises(ValueError):
                store.rename("a", "with space")
            with self.assertRaises(KeyError):
                store.rename("gone", "c")
            self.assertEqual({"a": 1, "b": 2}, store.all())

    def test_copy_is_a_second_variable_in_the_same_group(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "variables"
            store = VariableStore(folder)
            store.set("spot", {"x": 0.5})
            store.groups.put("spot", "positions")
            store.copy("spot", "spot_copy")
            store.set("spot", {"x": 1})  # the copy is its own value
            again = VariableStore(folder)
            self.assertEqual({"spot": {"x": 1}, "spot_copy": {"x": 0.5}}, again.all())
            self.assertEqual("positions", again.groups.of("spot_copy"))
            with self.assertRaisesRegex(ValueError, "already"):
                store.copy("spot", "spot_copy")


if __name__ == "__main__":
    unittest.main()
