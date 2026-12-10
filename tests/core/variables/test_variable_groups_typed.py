import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.variables.variable_groups import VariableGroups


class TestVariableGroupsTyped(unittest.TestCase):
    """His 12-08: "groups doesn't get updated if I make one in a different window": a group typed in a box shows
    in every group list before any variable is in it."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.path = Path(self._dir.name) / "variable_groups.json"

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_a_typed_group_is_listed_at_once(self) -> None:
        groups = VariableGroups(self.path)
        groups.put("count", "Counters")
        groups.remember("model states")
        groups.remember(" model states ")
        self.assertEqual(["Counters", "model states"], groups.names())
        self.assertEqual([], groups.members("model states"))

    def test_empty_and_wired_values_are_no_group(self) -> None:
        groups = VariableGroups(self.path)
        for value in ("", "  ", None, "${box}", "${box.n2.text}"):
            groups.remember(value)
        self.assertEqual([], groups.names())

    def test_typed_groups_are_not_written_to_the_file(self) -> None:
        groups = VariableGroups(self.path)
        groups.remember("model states")
        groups.put("count", "Counters")
        self.assertEqual(["Counters"], VariableGroups(self.path).names())


if __name__ == "__main__":
    unittest.main()
