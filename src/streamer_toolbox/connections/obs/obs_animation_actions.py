from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.boxes.animate_filter_setting import AnimateFilterSetting
from streamer_toolbox.connections.obs.boxes.animate_source_crop import AnimateSourceCrop
from streamer_toolbox.connections.obs.boxes.animate_source_position import AnimateSourcePosition
from streamer_toolbox.connections.obs.boxes.animate_source_rotation import AnimateSourceRotation
from streamer_toolbox.connections.obs.boxes.animate_source_size import AnimateSourceSize
from streamer_toolbox.connections.obs.boxes.animate_volume import AnimateVolume
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.actions.action_registry import ActionRegistry


class ObsAnimationActions:
    """OBS boxes that change something over time (SAMMI's Motion commands): a source's place, size, crop and
    turn, a filter's number setting, a volume. They share one ObsAnimator, so a new animation of the same thing
    takes over from the running one.

    One Box class per box, in boxes/."""

    def __init__(self, requests: ObsRequests, animator: ObsAnimator | None = None) -> None:
        self._requests = requests
        self._animator = animator or ObsAnimator()

    def add_to(self, actions: ActionRegistry) -> None:
        for kind in (AnimateSourcePosition, AnimateSourceSize, AnimateSourceCrop, AnimateSourceRotation,
                     AnimateFilterSetting, AnimateVolume):
            actions.add_box(kind(self._requests, self._animator), "obs")
