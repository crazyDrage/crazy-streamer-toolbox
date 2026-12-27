from typing import Any

from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.boxes.obs_animation_box import (FROM_HINT, SMOOTH_HINT, WAIT_HINT,
                                                                      ObsAnimationBox, number_or)
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.data.box_value import to_bool

SIDES = ("left", "top", "right", "bottom")


class AnimateSourceCrop(ObsAnimationBox):
    name = "animate_source_crop"
    label = "Animate source crop"
    help = "Cuts a source's sides in or out over some seconds (pixels of the source itself, like Edit Transform's " \
           "Crop), e.g. right 1920 → 0 wipes it in from the left. An empty side stays"
    labels = {"wait": "Wait until it's done", **{f"from_{side}": f"From {side}" for side in SIDES}}
    hints = {**{side: "pixels cut off this side; empty = stays" for side in SIDES},
             "seconds": "how long it takes, e.g. 1 or 0.5", "smooth": SMOOTH_HINT, "wait": WAIT_HINT,
             **{f"from_{side}": FROM_HINT for side in SIDES}}
    outputs = {side: "number" for side in SIDES}

    def __init__(self, requests: ObsRequests, animator: ObsAnimator) -> None:
        super().__init__(requests, animator)
        self._set_options(scene=requests.scene_names, source=requests.source_names)

    async def run(self, scene: str, source: str, left: Any = "", top: Any = "", right: Any = "", bottom: Any = "",
                  seconds: float = 1.0, smooth: str = "slow start and end", wait: bool = True, from_left: Any = "",
                  from_top: Any = "", from_right: Any = "", from_bottom: Any = "") -> dict[str, int]:
        item, now = await self._transform(scene, source)
        given = {"left": (left, from_left), "top": (top, from_top), "right": (right, from_right),
                 "bottom": (bottom, from_bottom)}
        start, end = {}, {}
        for side, (to, origin) in given.items():
            key = f"crop{side.capitalize()}"
            start[key] = number_or(origin, now.get(key, 0), f"From {side}")
            end[key] = number_or(to, start[key], side)
            if start[key] < 0 or end[key] < 0:
                raise ValueError(f"a crop can't be below 0 ({side})")
        await self._animator.animate((scene, item, "crop"), start, end, seconds, smooth,
                                     self._send_transform(scene, item), to_bool(wait),
                                     shape=lambda _name, value: max(round(value), 0))  # OBS crops whole pixels
        return {side: int(round(end[f"crop{side.capitalize()}"])) for side in SIDES}
