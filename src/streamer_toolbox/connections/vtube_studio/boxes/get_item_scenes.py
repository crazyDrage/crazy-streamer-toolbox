from typing import Any

from streamer_toolbox.connections.vtube_studio.boxes.vts_item_shared import Request
from streamer_toolbox.core.interfaces.box import Box

ACTION = "ToggleItemScene"


class GetItemScenes(Box):
    """His 12-07 notes ("I can't get a list of all item scenes of VTS", his load flow had a hand-built list "VTS
    item list"). His 12-08, after the pinning tests: "We will just list the item scenes with hotkeys, make only that
    one possible to switch on/off": VTS's API can only load a scene through its "Toggle item scene" hotkey and has
    no request for item scenes, so these are the scenes the loaded model has such a hotkey for."""

    name = "list_item_scenes"
    label = "Get item scenes"
    help = "Your item scenes the loaded model has a \"Toggle item scene\" hotkey for, showing or not (their names, " \
           "as Set item scene on/off takes them). Only those can be switched: VTube Studio's API can't load a " \
           "scene without its hotkey"
    group = "Items"
    outputs = {"scenes": "list"}

    def __init__(self, request: Request) -> None:
        self._request = request

    async def run(self) -> dict[str, Any]:
        answer = await self._request("HotkeysInCurrentModelRequest")
        scenes: list[str] = []
        for hotkey in answer.get("availableHotkeys", []):
            name = str(hotkey.get("file") or "")
            if hotkey.get("type") == ACTION and name and name not in scenes:
                scenes.append(name)
        return {"scenes": sorted(scenes, key=str.casefold)}
