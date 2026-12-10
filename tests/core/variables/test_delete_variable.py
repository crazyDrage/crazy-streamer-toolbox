import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.variables.boxes.delete_variable import DeleteVariable
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestDeleteVariable(unittest.IsolatedAsyncioTestCase):
    async def test_removes_the_variable_and_its_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "variables"
            store = VariableStore(folder)
            store.set("token", "abc")
            store.set("count", 3)
            self.assertTrue(await DeleteVariable(store).run(name="token"))
            self.assertEqual(["count"], store.names())
            self.assertEqual(["count.json"], [file.name for file in folder.iterdir()])

    async def test_a_missing_variable_is_fine(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = VariableStore(Path(tmp) / "variables")
            self.assertFalse(await DeleteVariable(store).run(name="nope"))

    async def test_only_a_variable_in_the_group(self) -> None:
        """His 12-08: Group first, Name follows it (like Get variable); one outside the Group stays."""
        with tempfile.TemporaryDirectory() as tmp:
            store = VariableStore(Path(tmp) / "variables")
            store.set("state_kit", 1)
            store.set("count", 3)
            store.groups.put("state_kit", "settings")
            box = DeleteVariable(store)
            self.assertEqual(({"name": "group"}, ["state_kit"]), (box.follows, await box.options["name"]("settings")))
            self.assertFalse(await box.run("settings", "count"))
            self.assertFalse(await box.run("No group", "state_kit"))
            self.assertEqual(["count", "state_kit"], store.names())
            self.assertTrue(await box.run("No group", "count"))
            self.assertTrue(await box.run("settings", "state_kit"))
            self.assertEqual([], store.names())
