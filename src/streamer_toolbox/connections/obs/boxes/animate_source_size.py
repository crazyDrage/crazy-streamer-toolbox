from typing import Any

from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.boxes.obs_animation_box import (FROM_HINT, SMOOTH_HINT, WAIT_HINT,
                                                                      ObsAnimationBox, empty, number_or)
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.data.box_value import to_bool

NO_BOUNDS = "OBS_BOUNDS_NONE"


class AnimateSourceSize(ObsAnimationBox):
    name = "animate_source_size"
    label = "Animate source size"
    help = "Grows or shrinks a source in a scene to width × height (pixels on the canvas) over some seconds. Only " \
           "one of them set: it keeps its shape. It grows from its anchor (Edit Transform → Positional " \
           "Alignment, top left unless changed)"
    labels = {"wait": "Wait until it's done", "from_width": "From width", "from_height": "From height"}
    hints = {"width": "empty = goes with the height, keeping the shape",
             "height": "empty = goes with the width, keeping the shape",
             "seconds": "how long it takes, e.g. 1 or 0.5", "smooth": SMOOTH_HINT, "wait": WAIT_HINT,
             "from_width": FROM_HINT, "from_height": FROM_HINT}
    outputs = {"width": "number", "height": "number"}

    def __init__(self, requests: ObsRequests, animator: ObsAnimator) -> None:
        super().__init__(requests, animator)
        self._set_options(scene=requests.scene_names, source=requests.source_names)

    async def run(self, scene: str, source: str, width: Any = "", height: Any = "", seconds: float = 1.0,
                  smooth: str = "slow start and end", wait: bool = True, from_width: Any = "",
                  from_height: Any = "") -> dict[str, float]:
        """A source with a bounding box (Set source size, Place like source give one) changes its box; any other
        changes its scale, worked out from its own size (its crop taken off), so the pixels come out right."""
        if empty(width) and empty(height):
            raise ValueError("which size? set a width, a height or both")
        item, now = await self._transform(scene, source)
        bounded = now.get("boundsType", NO_BOUNDS) != NO_BOUNDS
        if bounded:
            shown = (float(now.get("boundsWidth", 0)), float(now.get("boundsHeight", 0)))
        else:  # OBS's own width / height leave the crop out (his OBS 33, 12-22), so worked out here
            own = _own_size(now)
            shown = (own[0] * abs(float(now.get("scaleX", 1))), own[1] * abs(float(now.get("scaleY", 1))))
        start = (number_or(from_width, shown[0], "From width"), number_or(from_height, shown[1], "From height"))
        if start[0] <= 0 or start[1] <= 0:
            raise ValueError(f"{source} has no size yet (OBS says {start[0]:g} × {start[1]:g}), so there is "
                             f"nothing to grow from; give From width and From height")
        end = (number_or(width, 0, "width") if not empty(width) else start[0] * number_or(height, 0, "height") / start[1],
               number_or(height, 0, "height") if not empty(height) else start[1] * number_or(width, 0, "width") / start[0])
        if end[0] <= 0 or end[1] <= 0:
            raise ValueError(f"a size must be above 0, got {end[0]:g} × {end[1]:g}")
        if bounded:
            values = ({"boundsWidth": start[0], "boundsHeight": start[1]},
                      {"boundsWidth": end[0], "boundsHeight": end[1]})
        else:
            values = self._scales(now, start, end)
        await self._animator.animate((scene, item, "size"), *values, seconds, smooth,
                                     self._send_transform(scene, item), to_bool(wait))
        return {"width": round(end[0], 2), "height": round(end[1], 2)}

    @staticmethod
    def _scales(now: dict[str, Any], start: tuple[float, float],
                end: tuple[float, float]) -> tuple[dict[str, float], dict[str, float]]:
        """Pixels → scale: its own size with the crop taken off is what scale 1 shows. A flipped source (scale
        below 0) stays flipped."""
        own = _own_size(now)
        if own[0] <= 0 or own[1] <= 0:
            raise ValueError("the source shows nothing yet (no own size), so its size can't be animated")
        sign = (-1.0 if float(now.get("scaleX", 1)) < 0 else 1.0, -1.0 if float(now.get("scaleY", 1)) < 0 else 1.0)
        return ({"scaleX": sign[0] * start[0] / own[0], "scaleY": sign[1] * start[1] / own[1]},
                {"scaleX": sign[0] * end[0] / own[0], "scaleY": sign[1] * end[1] / own[1]})


def _own_size(now: dict[str, Any]) -> tuple[float, float]:
    """What scale 1 shows: the source's own size with the crop taken off."""
    return (float(now.get("sourceWidth", 0)) - float(now.get("cropLeft", 0)) - float(now.get("cropRight", 0)),
            float(now.get("sourceHeight", 0)) - float(now.get("cropTop", 0)) - float(now.get("cropBottom", 0)))
