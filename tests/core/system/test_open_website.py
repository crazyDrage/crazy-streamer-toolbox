import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.system.boxes.open_website import OpenWebsite


class TestOpenWebsite(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.opened: list[str] = []
        self.box = OpenWebsite(self.opened.append)
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name) / "sammi 2025" / "bridge"
        self.folder.mkdir(parents=True)
        self.page = self.folder / "bridge.html"
        self.page.write_text("<html></html>", encoding="utf-8")
        (self.folder / "tool.exe").write_bytes(b"MZ")

    def tearDown(self) -> None:
        self._dir.cleanup()

    async def test_opens_the_address(self) -> None:
        self.assertEqual({"url": "https://twitch.tv/x"}, await self.box.run(" https://twitch.tv/x "))
        self.assertEqual(["https://twitch.tv/x"], self.opened)

    async def test_without_a_scheme_gets_https(self) -> None:
        await self.box.run("twitch.tv/crazydrage")
        self.assertEqual(["https://twitch.tv/crazydrage"], self.opened)

    async def test_a_page_on_this_pc_as_a_file_link_or_a_path(self) -> None:
        """His 12-02: file:///C:/.../sammi.2025.2.0.x64/bridge/bridge.html "doesn't work"."""
        link = self.page.resolve().as_uri()
        self.assertIn("%20", link)
        await self.box.run(link)
        await self.box.run(str(self.page))
        self.assertEqual([link, link], self.opened)

    async def test_from_this_pc_only_pages_that_are_there(self) -> None:
        with self.assertRaisesRegex(ValueError, "only pages"):
            await self.box.run((self.folder / "tool.exe").resolve().as_uri())
        with self.assertRaisesRegex(ValueError, "only pages"):
            await self.box.run(str(self.folder / "tool.exe"))
        with self.assertRaisesRegex(FileNotFoundError, "no such page"):
            await self.box.run(str(self.folder / "gone.html"))
        self.assertEqual([], self.opened)

    async def test_only_web_addresses(self) -> None:
        for bad in ("", "ftp://example.com", "https://"):
            with self.assertRaises(ValueError, msg=bad):
                await self.box.run(bad)
        self.assertEqual([], self.opened)

    async def test_no_browser_fails(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "no browser"):
            await OpenWebsite(lambda url: False).run("https://example.com")


if __name__ == "__main__":
    unittest.main()
