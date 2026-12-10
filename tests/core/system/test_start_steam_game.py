import unittest

from streamer_toolbox.core.system.boxes.start_steam_game import StartSteamGame


class TestStartSteamGame(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.opened: list[str] = []
        self.box = StartSteamGame(self.opened.append)

    async def test_the_number_or_steams_link(self) -> None:
        """His 12-06: "we need something to start `steam://rungameid/665300`"."""
        for game in ("665300", " steam://rungameid/665300 ", "STEAM://rungameid/665300/", 665300, 665300.0):
            self.assertEqual({"link": "steam://rungameid/665300"}, await self.box.run(game), msg=repr(game))
        self.assertEqual(["steam://rungameid/665300"] * 5, self.opened)

    async def test_only_a_game_to_start(self) -> None:
        for bad in ("", None, "abc", "steam://uninstall/665300", "steam://rungameid/", "665300&x", "-1", 66.5):
            with self.assertRaisesRegex(ValueError, "not a Steam game", msg=repr(bad)):
                await self.box.run(bad)
        self.assertEqual([], self.opened)

    async def test_nothing_opened_it_fails(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "is Steam installed"):
            await StartSteamGame(lambda link: False).run("665300")


if __name__ == "__main__":
    unittest.main()
