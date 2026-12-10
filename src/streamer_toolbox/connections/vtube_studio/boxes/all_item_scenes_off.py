from typing import Any

from streamer_toolbox.connections.vtube_studio.boxes.vts_item_shared import Request
from streamer_toolbox.core.interfaces.box import Box


class AllItemScenesOff(Box):
    """His 12-08: "add a `all off` box for item scenes". Takes out every item that came with an item scene (VTS
    names its scene on each item: sceneName); items loaded on their own stay."""

    name = "item_scenes_all_off"
    label = "All item scenes off"
    help = "Switches every item scene off: takes out all items that came with an item scene. Items you or a flow " \
           "loaded on their own stay. Gives which scenes were on"
    group = "Items"
    outputs = {"scenes": "list"}

    def __init__(self, request: Request) -> None:
        self._request = request

    async def run(self) -> dict[str, Any]:
        items = (await self._request("ItemListRequest", {"includeItemInstancesInScene": True})) \
            .get("itemInstancesInScene", [])
        ids, scenes = [], []
        for item in items:
            scene = str(item.get("sceneName") or "")
            if scene and item.get("instanceID"):
                ids.append(item["instanceID"])
                if scene not in scenes:
                    scenes.append(scene)
        if ids:
            await self._request("ItemUnloadRequest", {"instanceIDs": ids,
                                                      "allowUnloadingItemsLoadedByUserOrOtherPlugins": True})
        return {"scenes": scenes}
