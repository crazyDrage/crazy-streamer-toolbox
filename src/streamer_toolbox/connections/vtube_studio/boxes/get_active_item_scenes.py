from typing import Any

from streamer_toolbox.connections.vtube_studio.boxes.vts_item_shared import Request
from streamer_toolbox.core.interfaces.box import Box


class GetActiveItemScenes(Box):
    """His 12-07 (save / load a model state from chat): what SAMMI's save kept as active_item_scenes. (Until 12-08
    it also gave the toolbox's item sets; they were removed, his "not worth keeping".)"""

    name = "get_item_scenes"
    label = "Which item scenes are on"
    help = "Which of your item scenes show now (their names, as Set item scene on/off takes them)"
    group = "Items"
    outputs = {"scenes": "list"}

    def __init__(self, request: Request) -> None:
        self._request = request

    async def run(self) -> dict[str, Any]:
        items = (await self._request("ItemListRequest", {"includeItemInstancesInScene": True})) \
            .get("itemInstancesInScene", [])
        scenes: list[str] = []
        for item in items:
            name = str(item.get("sceneName") or "")
            if name and name not in scenes:
                scenes.append(name)
        return {"scenes": scenes}
