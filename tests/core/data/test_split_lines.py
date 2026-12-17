import unittest

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.data.text_actions import TextActions


class TestSplitLines(unittest.IsolatedAsyncioTestCase):
    """His 12-14: "we need a box to split lines in string"."""

    async def asyncSetUp(self) -> None:
        self.actions = ActionRegistry()
        TextActions().add_to(self.actions)

    async def test_one_value_per_line_any_line_end(self) -> None:
        self.assertEqual(await self.actions.run("text.split_lines", text="first thing\r\n  second  \n\nthird\rlast"),
                         ["first thing", "second", "third", "last"])

    async def test_empty_lines_and_spaces_can_stay(self) -> None:
        self.assertEqual(await self.actions.run("text.split_lines", text=" a \n\n b", skip_empty="false",
                                                trim=False), [" a ", "", " b"])
        self.assertEqual(await self.actions.run("text.split_lines", text=" a \n  \n b", skip_empty=False),
                         ["a", "", "b"])
        self.assertEqual(await self.actions.run("text.split_lines", text=""), [])
