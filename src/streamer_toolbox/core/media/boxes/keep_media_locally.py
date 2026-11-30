import asyncio
import json
import logging
from typing import Any

from streamer_toolbox.core.flows.current_box import current_box
from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.media.media_buffer import MediaBuffer

log = logging.getLogger(__name__)


class KeepMediaLocally(Box):
    """A picture or video from the web, kept on this PC (MediaBuffer; his idea of 11-14), e.g. Twitch profile
    picture → this box → Send chat with its address. In a flow the address is the box's own (his 11-15):
    /toolbox/media/flows/box/<flow>/<box id>/<file>, and .../latest.png is the newest it kept. It downloads (it
    keeps its run wire, rule 22). When it can't
    keep the file, the web address goes on as it is (the overlay still shows it) and the log says why: one
    viewer's picture never stops a chat message.

    `emoji_dict` (his 11-14: "the keep media localy should be a seperate box", so the emote boxes don't download
    themselves): {name: address}, each picture kept under its name; the same dictionary comes out with the kept
    addresses."""

    name = "keep_locally"
    label = "Keep media locally"
    help = ("Downloads a picture or video once and keeps it on this PC; overlays then load it from the toolbox. "
            "Takes one address, or an emoji dictionary with many. If that doesn't work, the web address goes on "
            "as it is")
    outputs = {"address": "text", "file": "text", "kept": "yes_no", "emoji_dict": "object"}
    group = "Media"
    labels = {"url": "Web address", "name": "File name", "folder": "Folder", "max_mb": "Folder size (MB)",
              "file_mb": "Biggest file (MB)", "days": "Keep for (days)", "emoji_dict": "Emoji dictionary"}
    hints = {"url": "A picture or video on the internet (http / https). Empty = nothing to keep, empty out",
             "name": "Optional, after the file's code: the chatter's login gives 3f2a…_kit.png. Letters, digits and -",
             "folder": "Empty = this box's own folder. Boxes with the same name share the files and the sizes "
                       "(a picture used in several flows is downloaded once)",
             "max_mb": "When the folder is fuller, the files unused the longest go",
             "file_mb": "A bigger file isn't kept (its web address goes on)",
             "days": "Then it is downloaded again the next time; one nobody asked for in that many days goes. "
                     "0 = as long as there is room",
             "emoji_dict": "Many pictures at once, e.g. a wire from Twitch emotes' emoji_dict. The same dictionary "
                           "comes out, with the kept addresses"}

    def __init__(self, buffer: MediaBuffer) -> None:
        self._buffer = buffer

    async def run(self, url: str = "", name: str = "", folder: str = "", max_mb: float = 500, file_mb: float = 20,
                  days: float = 0, emoji_dict: Any = None) -> dict[str, Any]:
        url = str(url or "").strip()
        box = current_box.get()

        async def keep(address: str, called: str) -> tuple[str, str, bool]:
            try:
                kept = await self._buffer.keep(address, folder, float(max_mb), float(file_mb), float(days),
                                               str(called or ""), box)
            except Exception as e:  # noqa: BLE001 - the web address still works
                log.warning("Keep media locally: %s not kept (%s)", address[:120], e)
                return address, "", False
            return kept.address, str(kept.file), True

        address, file, done = await keep(url, name) if url else ("", "", False)
        pictures = _pictures(emoji_dict)
        results = await asyncio.gather(*(keep(picture, word) for word, picture in pictures.items()))
        return {"address": address, "file": file, "kept": done or (bool(results) and all(r[2] for r in results)),
                "emoji_dict": {word: result[0] for word, result in zip(pictures, results)}}


def _pictures(emoji_dict: Any) -> dict[str, str]:
    """{name: address} from what the field got; a dictionary written as JSON text counts too."""
    if isinstance(emoji_dict, str):
        try:
            emoji_dict = json.loads(emoji_dict) if emoji_dict.strip() else {}
        except ValueError:
            raise ValueError("the emoji dictionary isn't one (a wire from an emoji_dict)") from None
    if emoji_dict is None:
        return {}
    if not isinstance(emoji_dict, dict):
        raise ValueError("the emoji dictionary isn't one (a wire from an emoji_dict)")
    return {str(word): str(picture).strip() for word, picture in emoji_dict.items() if str(picture or "").strip()}
