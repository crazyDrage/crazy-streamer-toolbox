from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.media.boxes.keep_media_locally import KeepMediaLocally
from streamer_toolbox.core.media.boxes.local_file_address import LocalFileAddress
from streamer_toolbox.core.media.media_buffer import MediaBuffer


class MediaActions:
    """Boxes for media overlays load from the toolbox (MediaBuffer): Keep media locally (from the web) and Local
    file to web address (from this PC). One Box class per box, in boxes/."""

    def __init__(self, buffer: MediaBuffer) -> None:
        self._buffer = buffer

    def add_to(self, actions: ActionRegistry) -> None:
        for box in (KeepMediaLocally(self._buffer), LocalFileAddress(self._buffer)):
            actions.add_box(box, "media")
