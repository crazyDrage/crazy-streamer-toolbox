import asyncio
import re
import webbrowser
from typing import Any, Callable

from streamer_toolbox.core.interfaces.box import Box

GAME = re.compile(r"^(?:steam://rungameid/)?(\d+)/?$", re.IGNORECASE)  # 665300 or steam://rungameid/665300


class StartSteamGame(Box):
    """His 12-06: "we need something to start `steam://rungameid/665300`". Steam's own link, handed to the PC
    like a web address (Windows: os.startfile; Linux: xdg-open), so Steam starts the game. Only that link is
    built here, from the number: no other steam:// command (uninstall, ...) goes through this box."""

    name = "start_steam_game"
    label = "Start Steam game"
    help = "Has Steam start a game, like its Play button (Steam starts too if it is closed). Doesn't wait: the " \
           "flow goes on at once. The game's number (its App ID, in its store page address) or Steam's " \
           "link steam://rungameid/..."
    group = "Programs"
    flow_only = True
    labels = {"game": "Game (App ID)"}
    hints = {"game": "e.g. 665300 or steam://rungameid/665300"}
    outputs = {"link": "text"}

    def __init__(self, open_link: Callable[[str], Any] = webbrowser.open) -> None:
        self._open = open_link

    async def run(self, game: str) -> dict[str, Any]:
        if isinstance(game, float) and game.is_integer():  # a typed 665300 can arrive as a number
            game = int(game)
        found = GAME.match(str(game if game is not None else "").strip())
        if not found:
            raise ValueError(f"not a Steam game: {game!r} (its number, e.g. 665300, or steam://rungameid/665300)")
        link = f"steam://rungameid/{found.group(1)}"
        if await asyncio.to_thread(self._open, link) is False:
            raise RuntimeError(f"nothing on this PC opened {link} (is Steam installed?)")
        return {"link": link}
