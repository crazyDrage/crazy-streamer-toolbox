from typing import Any

from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.animation.smooth import Smooth
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.data.box_value import to_number
from streamer_toolbox.core.interfaces.box import Box

SMOOTH_HINT = "how it moves over its time, like SAMMI's Smooth: " + "; ".join(
    f"{name} = {means}" for name, means in Smooth.MEANS.items())
WAIT_HINT = "off: the flow goes on at once while it plays, e.g. to slide several sources at the same time"
FROM_HINT = "empty = from how it is now"


class ObsAnimationBox(Box):
    """What the obs animation boxes share (not a box itself: it has no run).

    OBS boxes that change a source over time instead of at once (SAMMI's Motion commands): its place, size, crop,
    turn, a filter's setting, a volume. Each goes from how it is now (or a From value) to the value set, in
    `seconds`, with a Smooth. A new animation of the same thing takes over from the one running."""

    group = "Animation"

    def __init__(self, requests: ObsRequests, animator: ObsAnimator) -> None:
        self._requests = requests
        self._animator = animator

    def _set_options(self, **more: Any) -> None:
        self.options = {"smooth": fixed_choices(Smooth.CHOICES), **more}

    async def _transform(self, scene: str, source: str) -> tuple[int, dict[str, Any]]:
        item = await self._requests.scene_item_id(scene, source)
        answer = await self._requests("GetSceneItemTransform", {"sceneName": scene, "sceneItemId": item})
        return item, answer.get("sceneItemTransform", {})

    def _send_transform(self, scene: str, item: int):
        async def send(values: dict[str, float]) -> None:
            await self._requests("SetSceneItemTransform", {"sceneName": scene, "sceneItemId": item,
                                                           "sceneItemTransform": values})
        return send


def number_or(value: Any, otherwise: float, field: str) -> float:
    """A field's number, `otherwise` when it is empty; text that isn't a number is refused by name."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return float(otherwise)
    number = to_number(value)
    if number is None:
        raise ValueError(f"{field} needs a number, not {value!r}")
    return number


def empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())
