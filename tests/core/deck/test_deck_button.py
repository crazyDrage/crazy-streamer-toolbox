import unittest

from streamer_toolbox.core.deck.deck_button import DeckButton


class TestDeckButton(unittest.TestCase):
    def test_state_on_look_and_ask_first_are_kept(self) -> None:
        button = DeckButton("Mic", "flow.mic", confirm=True, state="active", on_label="Muted", on_color="#e53935",
                            on_icon="mic_off", on_text_color="#000000")
        self.assertEqual(DeckButton.from_dict(button.to_dict()), button)

    def test_a_button_saved_before_has_none(self) -> None:
        button = DeckButton.from_dict({"label": "Old", "action": "flow.old"})
        self.assertEqual((button.confirm, button.state, button.on_label, button.on_color), (False, "", "", ""))
        self.assertEqual((button.again, button.again_seconds), ("alongside", 3.0))

    def test_pressed_again_is_kept_and_an_unknown_one_runs_side_by_side(self) -> None:
        button = DeckButton("Scene", "flow.scene", again="seconds", again_seconds=1.5)
        self.assertEqual(DeckButton.from_dict(button.to_dict()), button)
        self.assertEqual(DeckButton.from_dict({"label": "X", "action": "flow.x", "again": "never"}).again,
                         "alongside")

    def test_dont_ask_per_field_is_kept_and_empty_for_a_button_saved_before(self) -> None:
        """His 11-28: the human / dragon buttons leave obs_scene_name empty on purpose ("don't ask")."""
        button = DeckButton("human", "flow.obs_scene_human", no_ask=["obs_scene_name"])
        self.assertEqual(DeckButton.from_dict(button.to_dict()), button)
        self.assertEqual(DeckButton.from_dict({"label": "Old", "action": "flow.old"}).no_ask, [])

    def test_no_icon_is_kept_and_a_button_without_the_key_has_the_play_icon(self) -> None:
        """His 12-10: "an option to not have an icon (just text)"."""
        button = DeckButton("Just text", "flow.text", icon="")
        self.assertEqual(DeckButton.from_dict(button.to_dict()).icon, "")
        self.assertEqual(DeckButton.from_dict({"label": "Old", "action": "flow.old"}).icon, "play_arrow")
