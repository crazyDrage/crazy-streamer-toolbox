import unittest

from streamer_toolbox.core.deck.deck_button import DeckButton
from streamer_toolbox.core.deck.deck_presses import DeckPresses


class TestDeckPresses(unittest.TestCase):
    def setUp(self) -> None:
        self.now = 100.0
        self.presses = DeckPresses(clock=lambda: self.now)

    def test_side_by_side_runs_every_press(self) -> None:
        button = DeckButton("Sound", "flow.sound", x=0, y=0)
        key = DeckPresses.key("Main", button)
        self.assertEqual((self.presses.begin(key, button), self.presses.begin(key, button)), ("", ""))

    def test_until_finished_skips_while_one_runs(self) -> None:
        button = DeckButton("Start", "flow.start", x=1, y=0, again="finish")
        key = DeckPresses.key("Main", button)
        self.assertEqual(self.presses.begin(key, button), "")
        self.assertEqual(self.presses.begin(key, button), "still running")
        self.presses.end(key)
        self.assertEqual(self.presses.begin(key, button), "")

    def test_seconds_skips_presses_for_a_while_after_one_that_ran(self) -> None:
        button = DeckButton("Scene", "flow.scene", x=2, y=0, again="seconds", again_seconds=3)
        key = DeckPresses.key("Main", button)
        self.assertEqual(self.presses.begin(key, button), "")
        self.presses.end(key)  # done at once, still waits
        self.now += 1.2
        self.assertEqual(self.presses.begin(key, button), "wait 2 s")
        self.now += 1.8
        self.assertEqual(self.presses.begin(key, button), "")

    def test_a_skipped_press_does_not_restart_the_seconds(self) -> None:
        button = DeckButton("Scene", "flow.scene", x=2, y=0, again="seconds", again_seconds=3)
        key = DeckPresses.key("Main", button)
        self.presses.begin(key, button)
        self.now += 2
        self.presses.begin(key, button)  # skipped
        self.now += 1
        self.assertEqual(self.presses.refused(key, button), "")

    def test_buttons_on_other_cells_or_pages_are_apart(self) -> None:
        button = DeckButton("Start", "flow.start", x=0, y=0, again="finish")
        other = DeckButton("Start", "flow.start", x=1, y=0, again="finish")
        self.presses.begin(DeckPresses.key("Main", button), button)
        self.assertEqual(self.presses.refused(DeckPresses.key("Main", other), other), "")
        self.assertEqual(self.presses.refused(DeckPresses.key("Scenes", button), button), "")
