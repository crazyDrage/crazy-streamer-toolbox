import unittest

from streamer_toolbox.gui.components.flow_editor.value_lines_input import ValueLinesInput


class TestValueLinesKinds(unittest.TestCase):
    """His 12-13: a Value box's line has a kind, like the Input box's inputs."""

    def setUp(self) -> None:
        self.kinds = []
        self.lines = ValueLinesInput({"zip": "007", "n": "5"}, lambda lines, moved: None,
                                     kinds={"n": "number"}, on_kinds=self.kinds.append)

    def test_picking_a_kind_keeps_the_others(self) -> None:
        self.lines.set_kind("zip", "text")
        self.assertEqual(self.kinds[-1], {"n": "number", "zip": "text"})

    def test_guess_takes_the_kind_away(self) -> None:
        self.lines.set_kind("n", "")
        self.assertEqual(self.kinds[-1], {})


if __name__ == "__main__":
    unittest.main()
