from typing import Any

from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.interfaces.box import Box


class ObsSceneBox(Box):
    """What the obs scene boxes share (not a box itself: it has no run).

    OBS boxes for scenes and transitions: which transition a scene switch uses (and how long it takes), and
    what is in a scene (each source, shown or not), e.g. to hide everything in a For each."""

    def __init__(self, requests: ObsRequests) -> None:
        self._requests = requests

    async def transition_names(self) -> list[str]:
        return [t["transitionName"] for t in (await self._requests("GetSceneTransitionList"))["transitions"]]

    async def scene_item_pairs(self, wanted: str = "") -> list[dict[str, Any]]:
        """{scene, source, visible, item_id} for every source in every scene, also inside a group, top first;
        with `wanted` only that source's (Where is a source / Everything in all scenes)."""
        pairs: list[dict[str, Any]] = []
        for scene in await self._requests.scene_names():
            items = (await self._requests("GetSceneItemList", {"sceneName": scene}))["sceneItems"]
            pairs += _pairs(scene, items, wanted)
            for group in (i["sourceName"] for i in items if i.get("isGroup")):
                inside = (await self._requests("GetGroupSceneItemList", {"sceneName": group}))["sceneItems"]
                pairs += _pairs(group, inside, wanted)
        return pairs


def _pairs(scene: str, items: list[dict[str, Any]], wanted: str) -> list[dict[str, Any]]:
    ordered = sorted(items, key=lambda i: i.get("sceneItemIndex", 0), reverse=True)  # OBS: 0 = bottom
    return [{"scene": scene, "source": i["sourceName"], "visible": bool(i.get("sceneItemEnabled")),
             "item_id": i["sceneItemId"]} for i in ordered if not wanted or i["sourceName"] == wanted]
