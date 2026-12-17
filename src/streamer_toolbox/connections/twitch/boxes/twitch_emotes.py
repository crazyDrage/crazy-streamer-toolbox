import json
from typing import Any

from streamer_toolbox.core.interfaces.box import Box

# Twitch's address of an emote's picture: "default" is the moving one when it moves, 3.0 the biggest
EMOTE_PICTURE = "https://static-cdn.jtvnw.net/emoticons/v2/{id}/default/{theme}/3.0"
THEMES = ("dark", "light")


class TwitchEmotes(Box):
    """The emotes of a Twitch chat message as an emoji dictionary, {"Kappa": its picture's address} (his
    2026-11-16: "twitch emoji list, convert to {"emoji_text": "picture_url"}"), for an event's `emoji_dict`
    value: a text in the widget editor shows each word of the dictionary as its picture.

    It asks Twitch nothing: Twitch's chat says which words of a message are emotes (Chat gives them as
    `emotes`), the channel's own, Twitch's global ones and the ones a viewer has from other channels alike. The
    addresses are Twitch's; a Keep media locally box after it keeps the pictures on this PC (his 11-14: "the keep
    media localy should be a seperate box"). Only Twitch: another platform's emotes get a box of their own (his
    round 90)."""

    name = "emotes"
    label = "Get Twitch emotes in message"
    help = ("The emotes of a Twitch chat message as an emoji dictionary: each emote's name and its picture's "
            "address. For an event's emoji_dict value: a text shows those words as their pictures. Keep media "
            "locally after it keeps the pictures on this PC")
    outputs = {"emoji_dict": "object"}
    group = "Chat"
    labels = {"emotes": "Emotes of the message"}
    hints = {"emotes": "Chat's emotes (a wire from the Start box's emotes). Only Twitch's: check the platform "
                       "before. None: an empty dictionary",
             "theme": "The pictures for a dark or a light background (only some emotes differ)"}
    options = {"theme": lambda: _themes()}

    async def run(self, emotes: Any = None, theme: str = THEMES[0]) -> dict[str, Any]:
        if theme not in THEMES:
            raise ValueError(f"the theme is dark or light, not {theme!r}")
        if isinstance(emotes, str):
            try:
                emotes = json.loads(emotes) if emotes.strip() else []
            except ValueError:
                raise ValueError("the emotes aren't a list (a wire from Chat's emotes)") from None
        found = {}
        for emote in emotes if isinstance(emotes, list) else []:
            if isinstance(emote, dict) and str(emote.get("name") or "").strip() and emote.get("id"):
                found[str(emote["name"]).strip()] = EMOTE_PICTURE.format(id=emote["id"], theme=theme)
        return {"emoji_dict": found}


async def _themes() -> list[str]:
    return list(THEMES)
