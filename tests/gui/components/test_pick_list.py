import unittest
from unittest.mock import patch

from streamer_toolbox.gui.components.pick_list import PickList, shown_as


class TestPickList(unittest.TestCase):
    """The search, select then confirm, and what Enter does; how it looks is checked with screenshots."""

    def setUp(self) -> None:
        self.picked = []
        self.list = PickList(["Ann", "bob", 7, {"name": "Cat", "id": 3}, "Ann"], self.picked.append)
        # nothing is drawn in a test: the redraws are left out
        for name in ("_buttons", "_pick_button"):
            patcher = patch.object(PickList, name)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_the_search_ignores_case_and_keeps_the_place(self) -> None:
        self.list._search = "an"
        self.assertEqual(self.list.matches(), [(0, "Ann", "Ann"), (4, "Ann", "Ann")])

    def test_a_tap_only_selects_and_pick_sends_it(self) -> None:
        self.list.confirm()  # nothing selected yet
        self.list.select(3)
        self.assertEqual(self.picked, [])
        self.list.select(1)  # changed my mind
        self.list.confirm()
        self.assertEqual(self.picked, ["bob"])

    def test_enter_selects_the_first_match_and_enter_again_picks_it(self) -> None:
        self.list._search = "cat"
        self.list._enter()
        self.assertEqual((self.list.selected, self.picked), (3, []))
        self.list._enter()
        self.assertEqual(self.picked, [{"name": "Cat", "id": 3}])

    def test_enter_with_nothing_typed_or_found_does_nothing(self) -> None:
        self.list._enter()
        self.list._search = "zzz"
        self.list._enter()
        self.assertEqual((self.list.selected, self.picked), (None, []))

    def test_how_an_item_is_shown(self) -> None:
        self.assertEqual([shown_as(i) for i in (7, {"name": "Cat", "id": 3})], ["7", "name: Cat · id: 3"])


if __name__ == "__main__":
    unittest.main()
