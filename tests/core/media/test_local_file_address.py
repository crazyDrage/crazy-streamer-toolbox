import os
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.current_box import current_box
from streamer_toolbox.core.media.media_actions import MediaActions
from streamer_toolbox.core.media.media_buffer import MediaBuffer
from tests.fakes.fake_media_web import FakeMediaWeb

BOX = "media.local_file_address"


class TestLocalFileAddress(unittest.IsolatedAsyncioTestCase):
    """His 11-30: "local file to web address", e.g. a mod icon for Event · Send chat."""

    async def asyncSetUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        root = Path(self._dir.name)
        self.buffer = MediaBuffer(root / "cache", FakeMediaWeb().transport)
        self.actions = ActionRegistry()
        MediaActions(self.buffer).add_to(self.actions)
        self.icon = root / "pictures" / "mod.PNG"
        self.icon.parent.mkdir()
        self.icon.write_bytes(b"\x89PNG one")

    async def asyncTearDown(self) -> None:
        self._dir.cleanup()

    async def _run(self, **fields) -> dict:
        token = current_box.set(("event_chat", "n5"))
        try:
            return await self.actions.run(BOX, **fields)
        finally:
            current_box.reset(token)

    async def test_the_box_gives_its_own_address_and_the_toolbox_serves_the_copy(self) -> None:
        out = await self._run(path=f'"{self.icon}"', name="mod")  # as Windows' "Copy as path" gives it
        self.assertRegex(out["address"], r"^/toolbox/media/flows/box/event_chat/n5/[0-9a-f]{16}_mod\.png$")
        file = out["address"].rsplit("/", 1)[1]
        served = self.buffer.find_for_box("event_chat", "n5", file)
        self.assertEqual(b"\x89PNG one", served.read_bytes())
        self.assertEqual(served, self.buffer.find_for_box("event_chat", "n5", "latest.png"))

    async def test_the_same_file_is_copied_once_a_changed_one_again(self) -> None:
        first = await self._run(path=str(self.icon))
        self.assertEqual(first, await self._run(path=str(self.icon)))
        self.icon.write_bytes(b"\x89PNG two, bigger")
        stat = self.icon.stat()
        os.utime(self.icon, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))
        second = await self._run(path=str(self.icon))
        self.assertNotEqual(first["address"], second["address"])
        self.assertEqual(b"\x89PNG two, bigger", Path(second["file"]).read_bytes())

    async def test_only_pictures_and_videos_that_are_there(self) -> None:
        secret = self.icon.with_name("passwords.txt")
        secret.write_text("x", encoding="utf-8")
        for path, said in ((str(secret), "only pictures and videos"), ("", "empty"),
                           (str(self.icon.with_name("gone.png")), "no file"), ("mod.png", "whole path")):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, said):
                await self._run(path=path)

    async def test_a_file_too_big_isnt_copied(self) -> None:
        self.icon.write_bytes(b"x" * 2_000_000)
        with self.assertRaisesRegex(ValueError, "bigger than 1 MB"):
            await self._run(path=str(self.icon), file_mb=1)
