import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.variables.variable_store import VariableStore
from streamer_toolbox.gui.pages.variables_page import VariablesPage


class TestVariablesPageSide(unittest.TestCase):
    def test_a_row_per_group_and_no_group_last(self) -> None:
        """His 12-07: "add the side tab (left) like in flows"."""
        with tempfile.TemporaryDirectory() as folder:
            variables = VariableStore(Path(folder) / "variables")
            page = VariablesPage(variables, None)
            self.assertEqual([], page.side_items())
            for name in ("state_kit", "count", "old"):
                variables.set(name, 1)
            variables.groups.put("state_kit", "model states")
            variables.groups.put("gone", "empty group")  # a group whose variables are gone: no row
            self.assertEqual([("model states", "/variables?show=model%20states", "folder"),
                              ("No group", "/variables?show=_no_group", "folder_off")], page.side_items())


if __name__ == "__main__":
    unittest.main()
