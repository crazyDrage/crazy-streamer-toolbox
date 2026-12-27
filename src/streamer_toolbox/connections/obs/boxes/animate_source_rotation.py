from typing import Any

from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.boxes.obs_animation_box import (FROM_HINT, SMOOTH_HINT, WAIT_HINT,
                                                                      ObsAnimationBox, number_or)
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.data.box_value import to_bool


class AnimateSourceRotation(ObsAnimationBox):
    name = "animate_source_rotation"
    label = "Animate source rotation"
    help = "Turns a source in a scene to an angle (degrees, clockwise) over some seconds. Turn by: the degrees are " \
           "added, e.g. 360 spins it once. It turns around its anchor (Edit Transform → Positional Alignment)"
    labels = {"by": "Turn by, not to", "wait": "Wait until it's done", "from_degrees": "From degrees"}
    hints = {"degrees": "e.g. 90; with Turn by, 360 = once around, -360 = once the other way",
             "by": "on: the degrees are added to how it is turned now; off: the angle it ends at",
             "seconds": "how long it takes, e.g. 1 or 0.5", "smooth": SMOOTH_HINT, "wait": WAIT_HINT,
             "from_degrees": FROM_HINT}
    outputs = {"degrees": "number"}

    def __init__(self, requests: ObsRequests, animator: ObsAnimator) -> None:
        super().__init__(requests, animator)
        self._set_options(scene=requests.scene_names, source=requests.source_names)

    async def run(self, scene: str, source: str, degrees: Any = 0, by: bool = False, seconds: float = 1.0,
                  smooth: str = "slow start and end", wait: bool = True, from_degrees: Any = "") -> dict[str, float]:
        """OBS keeps an angle from 0 to 360: what is sent in between may be more (a spin), the end is put back
        into 0 to 360 so the next animation starts from what OBS shows."""
        item, now = await self._transform(scene, source)
        start = number_or(from_degrees, now.get("rotation", 0), "From degrees")
        end = start + number_or(degrees, 0, "degrees") if to_bool(by) else number_or(degrees, start, "degrees")
        await self._animator.animate((scene, item, "rotation"), {"rotation": start}, {"rotation": end}, seconds,
                                     smooth, self._send_transform(scene, item), to_bool(wait),
                                     shape=lambda _name, value: value % 360)
        return {"degrees": end % 360}
