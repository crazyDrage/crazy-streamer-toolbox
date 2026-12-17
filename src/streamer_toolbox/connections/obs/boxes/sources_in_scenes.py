from typing import Any

from streamer_toolbox.connections.obs.boxes.obs_scene_box import ObsSceneBox
from streamer_toolbox.connections.obs.obs_requests import ObsRequests


class SourcesInScenes(ObsSceneBox):
    """His round 82: "a list of (source, scene) pairs, where I can make every source visible / invisible with the
    result" (Show / hide sources takes it). His 12-15: a picked source can't be emptied in the form, so "split
    the box into all and one given": every source is Everything in all scenes now (AllSourcesUpgrade)."""

    name = "sources_in_scenes"
    label = "Where is a source"
    help = "Every scene a source is in: a list of {scene, source, visible, item_id}, one per scene (also inside " \
           "a group). Show / hide sources takes the list. For every source at once: Everything in all scenes"
    group = "Scenes"
    hints = {"source": "e.g. so-event"}

    def __init__(self, requests: ObsRequests) -> None:
        super().__init__(requests)
        self.options = {"source": self._requests.source_names}

    async def run(self, source: str) -> list[dict[str, Any]]:
        wanted = str(source or "").strip()
        if not wanted:
            raise ValueError("Where is a source needs a source. For every source: Everything in all scenes")
        return await self.scene_item_pairs(wanted)
