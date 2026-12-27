from typing import Any

from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.boxes.obs_animation_box import (FROM_HINT, SMOOTH_HINT, WAIT_HINT,
                                                                      ObsAnimationBox, number_or)
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.data.box_value import to_bool


class AnimateSourcePosition(ObsAnimationBox):
    name = "animate_source_position"
    label = "Animate source position"
    help = "Slides a source in a scene to x / y (pixels from the top left of the canvas) over some seconds. " \
           "Move by: x / y are added to where it is, e.g. x 1920 slides it one screen to the right, out of view"
    labels = {"by": "Move by, not to", "wait": "Wait until it's done", "from_x": "From x", "from_y": "From y"}
    hints = {"x": "empty = stays", "y": "empty = stays",
             "by": "on: x and y are how far it moves (-1920 = one screen to the left); off: where it ends up",
             "seconds": "how long the slide takes, e.g. 1 or 0.5", "smooth": SMOOTH_HINT, "wait": WAIT_HINT,
             "from_x": FROM_HINT, "from_y": FROM_HINT}
    outputs = {"x": "number", "y": "number"}

    def __init__(self, requests: ObsRequests, animator: ObsAnimator) -> None:
        super().__init__(requests, animator)
        self._set_options(scene=requests.scene_names, source=requests.source_names)

    async def run(self, scene: str, source: str, x: Any = "", y: Any = "", by: bool = False, seconds: float = 1.0,
                  smooth: str = "slow start and end", wait: bool = True, from_x: Any = "",
                  from_y: Any = "") -> dict[str, float]:
        item, now = await self._transform(scene, source)
        start = {"positionX": number_or(from_x, now.get("positionX", 0), "From x"),
                 "positionY": number_or(from_y, now.get("positionY", 0), "From y")}
        if to_bool(by):
            end = {"positionX": start["positionX"] + number_or(x, 0, "x"),
                   "positionY": start["positionY"] + number_or(y, 0, "y")}
        else:
            end = {"positionX": number_or(x, start["positionX"], "x"),
                   "positionY": number_or(y, start["positionY"], "y")}
        await self._animator.animate((scene, item, "position"), start, end, seconds, smooth,
                                     self._send_transform(scene, item), to_bool(wait))
        return {"x": end["positionX"], "y": end["positionY"]}
