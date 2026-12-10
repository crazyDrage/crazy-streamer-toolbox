from typing import Any

from streamer_toolbox.connections.vtube_studio.boxes.vts_item_shared import Request
from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.interfaces.box import Box

ACTION = "ToggleItemScene"


class SetItemScene(Box):
    """His 12-07 (save / load a model state from chat; SAMMI's load pressed each scene's hotkey when it had to
    change). VTS's API can't load an item scene: only the model's "Toggle item scene" hotkey does, and it turns the
    scene on or off depending on whether its items show (tried 12-07, research 24), so it is pressed only when
    needed. His 12-08: the list like Get item scenes (the scenes with a hotkey, his "make only that one possible to
    switch on/off"), any typed name, and Off takes the scene's items out (ItemUnloadRequest by sceneName)."""

    name = "set_item_scene"
    label = "Set item scene on/off"
    help = "Switches one of your item scenes on or off. Off: takes its items out (no hotkey needed). On: presses " \
           "the loaded model's \"Toggle item scene\" hotkey for it (VTube Studio's API can't load a scene without " \
           "one). Already like that: nothing happens. Gives whether it changed. The list has every item scene once " \
           "VTube Studio's program path is set on its tab (else only the ones with a hotkey); any name can be typed"
    group = "Items"
    labels = {"scene": "Item scene", "on": "On"}
    hints = {"scene": "An item scene's name (its file name without .itemscene.json)"}
    outputs = {"changed": "yes/no"}

    def __init__(self, request: Request) -> None:
        self._request = request
        self.options = {"scene": self.scenes}

    async def scenes(self) -> list[str]:
        return sorted({h["file"] for h in await self._hotkeys()}, key=str.casefold)

    async def run(self, scene: str, on: bool = True) -> dict[str, bool]:  # bool: a switch, like Set expression
        scene = str(scene or "").strip()
        if not scene:
            raise ValueError("no item scene given")
        items = await self._request("ItemListRequest", {"includeItemInstancesInScene": True})
        showing = [i["instanceID"] for i in items.get("itemInstancesInScene", [])
                   if i.get("sceneName") == scene and i.get("instanceID")]
        if bool(showing) == to_bool(on):
            return {"changed": False}
        if showing:
            await self._request("ItemUnloadRequest", {"instanceIDs": showing,
                                                      "allowUnloadingItemsLoadedByUserOrOtherPlugins": True})
            return {"changed": True}
        hotkey = next((h for h in await self._hotkeys() if h["file"] == scene), None)
        if hotkey is None:
            raise ValueError(f"the loaded model has no \"Toggle item scene\" hotkey for the item scene {scene!r}: "
                             f"VTube Studio's API can only switch a scene on with one (off works without)")
        await self._request("HotkeyTriggerRequest", {"hotkeyID": hotkey["hotkeyID"]})
        return {"changed": True}

    async def _hotkeys(self) -> list[dict[str, Any]]:
        answer = await self._request("HotkeysInCurrentModelRequest")
        return [h for h in answer.get("availableHotkeys", []) if h.get("type") == ACTION and h.get("file")]
