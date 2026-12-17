import unittest

from streamer_toolbox.core.data.boxes.change_case import ChangeCase
from streamer_toolbox.core.data.boxes.cut_text_ends import CutTextEnds
from streamer_toolbox.core.data.boxes.join_list_to_text import JoinListToText
from streamer_toolbox.core.data.boxes.replace_in_text import ReplaceInText
from streamer_toolbox.core.data.boxes.split_text import SplitText
from streamer_toolbox.core.data.boxes.text_ends_with import TextEndsWith
from streamer_toolbox.core.data.boxes.text_length import TextLength
from streamer_toolbox.core.data.boxes.text_starts_with import TextStartsWith
from streamer_toolbox.core.data.boxes.trim_text import TrimText


class TestTextActions(unittest.IsolatedAsyncioTestCase):
    async def test_split_and_join(self) -> None:
        self.assertEqual(await SplitText().run("  ll   5 "), ["ll", "5"])
        self.assertEqual(await SplitText().run("a,,b", ","), ["a", "b"])
        self.assertEqual(await SplitText().run(""), [])
        self.assertEqual(await JoinListToText().run(["ll", 5], " "), "ll 5")
        self.assertEqual(await JoinListToText().run('["a", "b"]'), "a, b")

    async def test_replace_length_case_trim(self) -> None:
        self.assertEqual(await ReplaceInText().run("Lizard lizard", "lizard", "fox"), "Lizard fox")
        self.assertEqual(await ReplaceInText().run("Lizard lizard", "LIZARD", "fox", ignore_case="true"), "fox fox")
        self.assertEqual(await ReplaceInText().run("a.b", ".", "\\1"), "a\\1b")  # nothing is a pattern
        self.assertEqual(await TextLength().run("fän"), 3)
        self.assertEqual(await ChangeCase().run("Right Arm", "lower"), "right arm")
        self.assertEqual(await ChangeCase().run("right arm", "title"), "Right Arm")
        self.assertEqual(await TrimText().run("  hi \n"), "hi")
        with self.assertRaises(ValueError):
            await ChangeCase().run("x", "sideways")

    async def test_starts_and_ends_with(self) -> None:
        self.assertTrue(await TextStartsWith().run("!fox hi", "!fox"))
        self.assertFalse(await TextStartsWith().run("!Fox hi", "!fox"))
        self.assertTrue(await TextStartsWith().run("!Fox hi", "!fox", ignore_case="true"))
        self.assertTrue(await TextStartsWith().run("anything", ""))
        self.assertTrue(await TextEndsWith().run("hi fox?", "?"))
        self.assertFalse(await TextEndsWith().run("hi FOX", "fox"))
        self.assertTrue(await TextEndsWith().run("hi FOX", "fox", ignore_case=True))
        self.assertTrue(await TextStartsWith().run(123, "12"))  # not text: read as text

    async def test_cut_from_start_and_end(self) -> None:
        self.assertEqual(await CutTextEnds().run("!fox", 1), "fox")
        self.assertEqual(await CutTextEnds().run("[fox]", 1, 1), "fox")
        self.assertEqual(await CutTextEnds().run("fox!!", end="2"), "fox")  # a field gives text
        self.assertEqual(await CutTextEnds().run("fox", 0, 0), "fox")  # [0:-0] would be empty: it isn't
        self.assertEqual(await CutTextEnds().run("fox", 2, 1), "")
        self.assertEqual(await CutTextEnds().run("fox", 5, 5), "")
        self.assertEqual(await CutTextEnds().run("fox", "", ""), "fox")
        with self.assertRaises(ValueError):
            await CutTextEnds().run("fox", -1)


if __name__ == "__main__":
    unittest.main()
