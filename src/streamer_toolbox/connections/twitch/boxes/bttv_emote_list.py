from collections.abc import AsyncIterator, Callable
from typing import Any

from streamer_toolbox.core.flows.flow_wire import DONE
from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.widgets.emote_lookup import EmoteLookup

NOT_REACHED = "not_reached"


class BttvEmoteList(Box):
    """All BetterTTV emotes of a channel and the global ones, {code: picture's address}. It asks BetterTTV every time
    it runs, like Twitch profile picture asks Twitch, so a flow puts it behind Remembered value (his 11-23: "You did
    something similar with `Cache · Remembered value`, `Twitch · Twitch profile picture`, `Media · Keep media
    locally`"). When BetterTTV can't be reached it leaves by 'not reached', so that isn't remembered as "no emotes"
    and a chat goes on. `own_id()`: your channel's Twitch id."""

    name = "bttv_emote_list"
    label = "Ask BetterTTV for emote list"
    help = ("Asks BetterTTV for a channel's emotes and the global ones. Put it behind Remembered value, so it isn't "
            "asked for every message. Out 'not reached' when BetterTTV doesn't answer")
    group = "Chat"
    flow_only = True
    ports = (DONE, NOT_REACHED)
    outputs = {"emotes": "object"}
    labels = {"channel": "Twitch channel id"}
    hints = {"channel": "Whose BetterTTV emotes: a Twitch user id. Empty: your channel's"}

    def __init__(self, lookup: EmoteLookup, own_id: Callable[[], str]) -> None:
        self._lookup = lookup
        self._own_id = own_id

    async def run(self, channel: str = "") -> AsyncIterator[tuple[str, dict[str, Any]]]:
        emotes = await self._lookup.bttv(str(channel or "").strip() or self._own_id())
        port, given = (NOT_REACHED, {"emotes": {}}) if emotes is None else (DONE, {"emotes": emotes})

        async def go() -> AsyncIterator[tuple[str, dict[str, Any]]]:
            yield port, given

        return go()
