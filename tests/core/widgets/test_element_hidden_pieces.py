import unittest

from streamer_toolbox.core.widgets.element_design import ElementDesign


class ElementHiddenPiecesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.design = ElementDesign.new()
        self.name = self.design.add(0, "text")

    def test_hidden_until_a_box_shows_it(self):
        self.assertFalse(self.design.hidden(0, self.name))
        self.design.set_hidden(0, self.name, True)
        self.assertTrue(self.design.hidden(0, self.name))
        self.assertTrue(self.design.starts_hidden(self.name))
        self.design.set_hidden(0, self.name, False)
        self.assertNotIn("hidden", self.design.piece(0, self.name).get("toolbox", {}))
        self.assertFalse(self.design.starts_hidden(self.name))

    def test_item_names_once_over_all_layers(self):
        layer = self.design.add_layer("follower", "Follow")
        other = self.design.add(layer, "image")
        self.assertEqual(self.design.add(layer, "text"), self.name)  # the same name in two layers
        self.assertEqual(self.design.item_names(), [self.name, other])
        self.design.set_hidden(layer, self.name, True)
        self.assertTrue(self.design.starts_hidden(self.name))
        self.assertFalse(self.design.starts_hidden("nothing"))


if __name__ == "__main__":
    unittest.main()
