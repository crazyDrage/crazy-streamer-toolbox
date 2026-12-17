import re
from typing import Any

from streamer_toolbox.core.interfaces.box import Box


class BttvEmotes(Box):
    """The BetterTTV emotes of a chat message as an emoji dictionary of their own (his 11-16: "add the betterTTV
    one now", "I would do a different dict, and then add the 2 dicts together"): each whole word of the message
    that is in `emotes`, with its picture. Join objects puts it together with Twitch emotes' for Send chat's
    emoji_dict.

    It asks nobody (his 11-23, the same idea as the profile picture): `emotes` comes from BetterTTV emote list
    behind a Remembered value, and a Keep media locally box after it keeps the pictures on this PC."""

    name = "bttv_emotes"
    label = "Get BetterTTV emotes in message"
    help = ("The BetterTTV emotes of a chat message as an emoji dictionary: each word that is in the emote list, "
            "and its picture. Join objects adds it to Twitch emotes' one. Keep media locally after it keeps the "
            "pictures on this PC")
    outputs = {"emoji_dict": "object"}
    group = "Chat"
    labels = {"message": "Message", "emotes": "Emotes"}
    hints = {"message": "The chat message (a wire from the Start box's message)",
             "emotes": "The emotes to look for: a wire from BetterTTV emote list, or from the Remembered value "
                       "that keeps it. None: an empty dictionary"}

    async def run(self, message: Any = "", emotes: Any = None) -> dict[str, Any]:
        known = emotes if isinstance(emotes, dict) else {}
        words = set(re.findall(r"\S+", str(message or "")))
        return {"emoji_dict": {word: known[word] for word in sorted(words) if word in known}}
