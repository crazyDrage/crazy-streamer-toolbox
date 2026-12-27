from pathlib import Path
from typing import Any

from streamer_toolbox.connections.obs.boxes.obs_audio_box import MONITORING
from streamer_toolbox.connections.obs.obs_request_error import ObsRequestError
from streamer_toolbox.core.media.mp4_header_probe import Mp4HeaderProbe

STARTED = ("OBS_MEDIA_STATE_PLAYING", "OBS_MEDIA_STATE_PAUSED", "OBS_MEDIA_STATE_BUFFERING")
FINISHED = ("OBS_MEDIA_STATE_ENDED", "OBS_MEDIA_STATE_ERROR")
ADDRESS_STARTS = ("http://", "https://")  # a "file" that starts like this is played from the internet
# what a placed copy takes over from the source it is placed like (the rest are OBS's read-only facts)
PLACE = ("positionX", "positionY", "rotation", "alignment", "boundsAlignment", "cropLeft", "cropRight", "cropTop",
         "cropBottom")


def fitted_like(now: dict[str, Any]) -> dict[str, Any]:
    """The transform that puts a source where another one is (`now`: that one's GetSceneItemTransform), fitted into
    its box: its bounds, or the size it is shown at. One with no size of its own right now (an empty Media Source,
    sound only) gives its scale instead (his 12-09: Play video once, then Add source to scenes)."""
    place = {k: now[k] for k in PLACE if k in now}
    has_bounds = now.get("boundsType", "OBS_BOUNDS_NONE") != "OBS_BOUNDS_NONE"
    place.update({"boundsType": now["boundsType"] if has_bounds else "OBS_BOUNDS_SCALE_INNER",
                  "boundsWidth": now["boundsWidth"] if has_bounds else now.get("width", 0),
                  "boundsHeight": now["boundsHeight"] if has_bounds else now.get("height", 0)})
    if place["boundsWidth"] <= 0 or place["boundsHeight"] <= 0:  # the other one has no size: its scale
        for key in ("boundsType", "boundsWidth", "boundsHeight"):
            place.pop(key)
        place.update({k: now[k] for k in ("scaleX", "scaleY") if k in now})
    return place


async def with_file_size(requests: Any, source: str, now: dict[str, Any]) -> dict[str, Any]:
    """A template that shows nothing right now (a Media Source that isn't playing: OBS gives it width 0) but has a
    video file set: the size that video is shown at, from the file (his 12-23 video soundboard: the template is
    a stopped 640x360 video at 0.314, so a 220x220 video came out 69 px and a 640x800 one too tall). Without a file
    or a size in it, `now` as it is (then its scale is taken over, as before)."""
    has_bounds = now.get("boundsType", "OBS_BOUNDS_NONE") != "OBS_BOUNDS_NONE"
    if has_bounds or (now.get("width", 0) > 0 and now.get("height", 0) > 0):
        return now
    try:
        settings = (await requests("GetInputSettings", {"inputName": source})).get("inputSettings", {})
    except ObsRequestError:  # a scene or a group: no settings of its own
        return now
    file = str(settings.get("local_file") or "").strip()
    size = Mp4HeaderProbe().probe(Path(file)) if file else None
    if size is None:
        return now
    width = (size.width - now.get("cropLeft", 0) - now.get("cropRight", 0)) * abs(now.get("scaleX", 1.0))
    height = (size.height - now.get("cropTop", 0) - now.get("cropBottom", 0)) * abs(now.get("scaleY", 1.0))
    return {**now, "width": width, "height": height} if width > 0 and height > 0 else now


def _seconds(milliseconds: Any) -> float:
    """OBS gives media times in ms, or nothing / -1 when it doesn't know (yet)."""
    if not isinstance(milliseconds, (int, float)) or milliseconds < 0:
        return 0.0
    return round(milliseconds / 1000, 3)


async def _monitoring() -> list[str]:
    return list(MONITORING)
