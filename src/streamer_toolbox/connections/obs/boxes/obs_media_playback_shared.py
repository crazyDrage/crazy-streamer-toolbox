from typing import Any

from streamer_toolbox.connections.obs.boxes.obs_audio_box import MONITORING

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


def _seconds(milliseconds: Any) -> float:
    """OBS gives media times in ms, or nothing / -1 when it doesn't know (yet)."""
    if not isinstance(milliseconds, (int, float)) or milliseconds < 0:
        return 0.0
    return round(milliseconds / 1000, 3)


async def _monitoring() -> list[str]:
    return list(MONITORING)
