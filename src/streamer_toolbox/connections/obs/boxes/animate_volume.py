from typing import Any

from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.boxes.obs_animation_box import (FROM_HINT, SMOOTH_HINT, WAIT_HINT,
                                                                      ObsAnimationBox, number_or)
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.data.box_value import to_bool


class AnimateVolume(ObsAnimationBox):
    name = "animate_volume"
    label = "Animate volume"
    help = "Fades an audio source's volume to a value over some seconds, 0 = silent, 1 = full (like Set volume), " \
           "e.g. music down to 0.2 while an alert plays"
    labels = {"wait": "Wait until it's done", "from_volume": "From volume"}
    hints = {"volume": "0 to 1, e.g. 0 = fade out", "seconds": "how long the fade takes, e.g. 2",
             "smooth": SMOOTH_HINT, "wait": WAIT_HINT, "from_volume": FROM_HINT}
    outputs = {"volume": "number"}

    def __init__(self, requests: ObsRequests, animator: ObsAnimator) -> None:
        super().__init__(requests, animator)
        self._set_options(source=requests.input_names)

    async def run(self, source: str, volume: Any, seconds: float = 1.0, smooth: str = "slow start and end",
                  wait: bool = True, from_volume: Any = "") -> dict[str, float]:
        now = (await self._requests("GetInputVolume", {"inputName": source})).get("inputVolumeMul", 1.0)
        start = max(number_or(from_volume, now, "From volume"), 0.0)
        end = max(number_or(volume, start, "volume"), 0.0)

        async def send(values: dict[str, float]) -> None:
            await self._requests("SetInputVolume", {"inputName": source, "inputVolumeMul": values["volume"]})

        await self._animator.animate((source, "volume"), {"volume": start}, {"volume": end}, seconds, smooth, send,
                                     to_bool(wait))
        return {"volume": end}
