from typing import TYPE_CHECKING, Any

from streamer_toolbox.connections.obs.boxes.obs_media_playback_shared import _monitoring
from streamer_toolbox.core.files.file_types import MEDIA_TYPES
from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.connections.obs.obs_media_playback import ObsMediaPlayback


class PlayVideoOnce(Box):
    name = "play_video_once"
    label = "Play video once"
    help = "Plays a video (or sound) file, or one at an address (https://..., e.g. from Clip video address), in " \
           "a scene with its own new Media Source: sound settings like the Audio Mixer's, the place and size of " \
           "another source if you like (then right above or under it, with its sound settings where yours are empty), and " \
           "the source is removed again when the video is over"
    group = "Media"
    labels = {"place_like": "Place like source", "wait": "Wait until it's over", "name": "Source name",
              "under": "Under, not over"}
    editors = {"place": "obs_placement"}
    hints = {"name": "the new source's name in OBS (his 12-09); empty = the Place like source's name + _ and 6 "
                     "letters (e.g. clip_spot_3f9a1c), without one temp_video_3f9a1c. Two at once need two names",
             "monitoring": "empty = like the Place like source, or monitor and output without one",
             "tracks": "audio tracks, e.g. 1, 2 (empty = like the Place like source, or OBS's default)",
             "volume": "0 to 1 (empty = like the Place like source, or 1)",
             "place_like": "takes this source's place and size in the scene (e.g. sound_alert) and goes right "
                           "above it; the sound settings left empty are its. Empty = top left, own size. Or set "
                           "up a place of its own below",
             "under": "on: right under the Place like source; off: right above it",
             "wait": "off: the flow goes on as soon as it plays (seconds = how long it is), the source still "
                     "goes when it's over"}
    outputs = {"seconds": "number", "source": "text"}
    files = {"file": MEDIA_TYPES}

    def __init__(self, obs_media_playback: "ObsMediaPlayback") -> None:
        self._obs_media_playback = obs_media_playback
        self.options = {"scene": self._obs_media_playback._requests.scene_names, "monitoring": _monitoring,
                        "place_like": self._obs_media_playback._requests.source_names}

    async def run(self, scene: str, file: str, name: str = "", monitoring: str = "", tracks: Any = "",
                  volume: Any = "", place_like: str = "", under: bool = False, wait: bool = True,
                  place: Any = "") -> dict[str, Any]:
        return await self._obs_media_playback.play_once(scene, file, monitoring, tracks, volume, place_like, wait, place,
                                                        name=name, under=under)
