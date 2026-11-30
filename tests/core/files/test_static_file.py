import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.files.boxes.static_file import StaticFile
from streamer_toolbox.core.files.static_folder import StaticFolder


class TestStaticFile(unittest.IsolatedAsyncioTestCase):
    """His 11-30: "a seperate box, where we can only select from the static folder"."""

    async def asyncSetUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        root = Path(self._dir.name)
        (root / "static" / "icons").mkdir(parents=True)
        (root / "static" / "icons" / "mod.png").write_bytes(b"png")
        (root / "toolbox.toml").write_text("token", encoding="utf-8")
        self.box = StaticFile(StaticFolder(root / "static"))
        self.actions = ActionRegistry()
        self.actions.add_box(self.box, "media")

    async def asyncTearDown(self) -> None:
        self._dir.cleanup()

    async def test_the_field_lists_the_folders_files(self) -> None:
        self.assertEqual({"": "None", "icons/mod.png": "icons/mod.png"}, await self.box.options["file"]())

    async def test_gives_the_address(self) -> None:
        out = await self.actions.run("media.static_file", file="icons/mod.png")
        self.assertEqual("/toolbox/static/icons/mod.png", out["address"])
        self.assertEqual(b"png", Path(out["file"]).read_bytes())

    async def test_none_gives_empty_texts(self) -> None:
        """His 11-30: "It is for removing an option"."""
        self.assertEqual({"address": "", "file": ""}, await self.actions.run("media.static_file", file=""))

    async def test_nothing_outside_the_folder_and_nothing_gone(self) -> None:
        for file, said in (("../toolbox.toml", "no file"), ("gone.png", "no file")):
            with self.subTest(file=file), self.assertRaisesRegex(ValueError, said):
                await self.actions.run("media.static_file", file=file)
