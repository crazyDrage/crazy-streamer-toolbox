from typing import Any

from streamer_toolbox.core.flows.current_box import current_box
from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.media.media_buffer import FILE_KINDS, MediaBuffer


class LocalFileAddress(Box):
    """A picture or video on this PC as an address overlays can load (his 11-30: "local file to web address",
    e.g. a mod icon for Event · Send chat). The file is copied into the media buffer, so the toolbox only ever
    serves what a flow chose, never the PC's folders; in a flow the address is the box's own, like Keep media
    locally's. A changed file is copied again and gets a new address (an overlay doesn't show the old one from
    its cache). Flow only: no caller of the API picks files on this PC."""

    name = "local_file_address"
    label = "Local file to web address"
    help = ("Gives a picture or video on this PC an address overlays can load from the toolbox, e.g. a mod icon "
            "for Send chat. The file is copied into the toolbox; change it, and the next run copies it again")
    outputs = {"address": "text", "file": "text"}
    group = "Media"
    flow_only = True
    files = {"path": tuple(FILE_KINDS)}
    labels = {"path": "File", "name": "File name", "folder": "Folder", "max_mb": "Folder size (MB)",
              "file_mb": "Biggest file (MB)"}
    hints = {"path": "A picture or video on this PC (png, jpg, gif, webp, apng, avif, webm, mp4)",
             "name": "Optional, after the file's code: mod gives 3f2a…_mod.png. Letters, digits and -",
             "folder": "Empty = this box's own folder. Boxes with the same name share it",
             "max_mb": "When the folder is fuller, the files unused the longest go",
             "file_mb": "A bigger file isn't copied (the box fails)"}

    def __init__(self, buffer: MediaBuffer) -> None:
        self._buffer = buffer

    async def run(self, path: str = "", name: str = "", folder: str = "", max_mb: float = 500,
                  file_mb: float = 20) -> dict[str, Any]:
        kept = await self._buffer.keep_file(path, folder, float(max_mb), float(file_mb), str(name or ""),
                                            current_box.get())
        return {"address": kept.address, "file": str(kept.file)}
