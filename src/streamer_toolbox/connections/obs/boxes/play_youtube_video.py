from typing import TYPE_CHECKING, Any

from streamer_toolbox.connections.obs.boxes.obs_media_playback_shared import _monitoring
from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.connections.obs.obs_media_playback import ObsMediaPlayback


class PlayYoutubeVideo(Box):
    """His 12-23: "a box which is taking a youtube link and plays in OBS ... No downloading"."""

    name = "play_youtube"
    label = "Play YouTube video"
    help = "Plays a YouTube video from its link in a scene, nothing downloaded: a new Browser source with " \
           "YouTube's own player, the sound in OBS's Audio Mixer, the place and size of another source if you " \
           "like; the source goes again when the video is over. Some videos can't be played outside YouTube " \
           "(their owner turned it off): the box says so"
    group = "Media"
    labels = {"link": "YouTube link", "place_like": "Place like source", "wait": "Wait until it's over",
              "name": "Source name", "under": "Under, not over", "start_at": "Start at (s)",
              "stop_after": "Stop after (s)"}
    editors = {"place": "obs_placement"}
    hints = {"link": "e.g. https://www.youtube.com/watch?v=... or https://youtu.be/... (a ?t=90 in it starts there)",
             "name": "the new source's name in OBS; empty = the Place like source's name + _ and 6 letters, "
                     "without one youtube_3f9a1c",
             "monitoring": "empty = like the Place like source, or monitor and output without one",
             "tracks": "audio tracks, e.g. 1, 2 (empty = like the Place like source, or OBS's default)",
             "volume": "0 to 1 (empty = like the Place like source, or 1)",
             "place_like": "takes this source's place and size in the scene and goes right above it; the sound "
                           "settings left empty are its. Empty = top left at Width x Height",
             "under": "on: right under the Place like source; off: right above it",
             "start_at": "empty = from the start (or the link's ?t=)",
             "stop_after": "empty = until the video ends; e.g. 15 plays only 15 seconds of it",
             "width": "the player's size in pixels (default 1920 x 1080); Place like fits it into that source",
             "wait": "off: the flow goes on as soon as it plays (seconds = how long it will play), the source "
                     "still goes when it's over"}
    outputs = {"seconds": "number", "source": "text"}

    def __init__(self, obs_media_playback: "ObsMediaPlayback") -> None:
        self._playback = obs_media_playback
        self.options = {"scene": obs_media_playback._requests.scene_names, "monitoring": _monitoring,
                        "place_like": obs_media_playback._requests.source_names}

    async def run(self, scene: str, link: str, name: str = "", monitoring: str = "", tracks: Any = "",
                  volume: Any = "", place_like: str = "", under: bool = False, wait: bool = True,
                  place: Any = "", start_at: Any = "", stop_after: Any = "", width: Any = 1920,
                  height: Any = 1080) -> dict[str, Any]:
        return await self._playback.play_youtube(scene, link, name, monitoring, tracks, volume, place_like, under,
                                                 wait, place, start_at, stop_after, width, height)
