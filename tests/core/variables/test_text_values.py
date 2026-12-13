import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.data.boxes.build_text import BuildText
from streamer_toolbox.core.variables.text_values import TextValues
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestTextValues(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = VariableStore(Path(self.tmp.name) / "variables")
        self.store.set("twitch_sub_points", 12)
        self.store.text_names.put("twitch_sub_points", "Sub points")
        self.store.set("twitch_latest_follower", "Kit")
        self.store.text_names.put("twitch_latest_follower", "last_follow")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_both_brackets_and_what_is_unknown_stays(self) -> None:
        text = TextValues(self.store).fill("{Sub points} / [sub points] [a note] {nope}")
        self.assertEqual(text, "12 / 12 [a note] {nope}")

    def test_a_value_of_its_own_wins(self) -> None:
        """His 12-11: "If we have a local last_follow and a global last_follow, we will use the local variable"."""
        self.assertEqual(TextValues(self.store).fill("{last_follow}", {"last_follow": "Vex"}), "Vex")
        self.assertEqual(TextValues(self.store).fill("{last_follow}"), "Kit")

    def test_used_names_the_variables(self) -> None:
        self.assertEqual(TextValues(self.store).used("[Sub points] {last_follow} [x] {Sub points}"),
                         ["twitch_sub_points", "twitch_latest_follower"])

    async def test_build_text_reads_its_lines_then_the_variables(self) -> None:
        box = BuildText(self.store)
        self.assertEqual(await box.run(text="{name} gave {amount}! [Sub points] points", name="Kit", amount=5),
                         "Kit gave 5! 12 points")
        self.assertEqual(await BuildText().run(text="{name} [Sub points]", name=None), " [Sub points]")


if __name__ == "__main__":
    unittest.main()
