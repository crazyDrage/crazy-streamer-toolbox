import unittest

from streamer_toolbox.gui.components.flow_editor.box_width import DEFAULT, BoxWidth


class TestBoxWidth(unittest.TestCase):
    """His 12-23: "fixed: width, variable: width from xxx to xxx"."""

    def test_nothing_saved_is_as_before(self) -> None:
        self.assertEqual(DEFAULT, BoxWidth.clean(None))
        self.assertEqual({"--tb-box-w": "max-content", "--tb-box-min": "200px", "--tb-box-max": "300px"},
                         BoxWidth.css(None))

    def test_fixed_is_one_width(self) -> None:
        self.assertEqual({"--tb-box-w": "240px", "--tb-box-min": "240px", "--tb-box-max": "240px"},
                         BoxWidth.css({"mode": "fixed", "fixed": 240}))

    def test_variable_from_to(self) -> None:
        self.assertEqual({"--tb-box-w": "max-content", "--tb-box-min": "180px", "--tb-box-max": "420px"},
                         BoxWidth.css({"mode": "variable", "min": 180, "max": 420}))

    def test_odd_values_are_put_right(self) -> None:
        self.assertEqual({"mode": "variable", "fixed": 800, "min": 150, "max": 400},
                         BoxWidth.clean({"mode": "?", "fixed": 5000, "min": 400, "max": "150"}))
        self.assertEqual(120, BoxWidth.clean({"fixed": 3})["fixed"])
        self.assertEqual(260, BoxWidth.clean({"fixed": "wide"})["fixed"])


if __name__ == "__main__":
    unittest.main()
