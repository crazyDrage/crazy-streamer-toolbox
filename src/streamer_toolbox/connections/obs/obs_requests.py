from collections.abc import Awaitable, Callable
from typing import Any

import simpleobsws

from streamer_toolbox.connections.obs.obs_request_error import ObsRequestError

Call = Callable[[simpleobsws.Request], Awaitable[simpleobsws.RequestResponse]]
MEDIA_KINDS = ("ffmpeg_source", "vlc_source")
NOT_FOUND = 600  # obs-websocket's ResourceNotFound


class ObsRequests:
    """One obs-websocket request with its answer (a failure raises ObsRequestError), and the name lists the box
    pickers share: scenes, sources (inputs), media sources, filters by source."""

    def __init__(self, call: Call) -> None:
        self._call = call

    async def __call__(self, kind: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        response = await self._call(simpleobsws.Request(kind, data))
        if not response.ok():
            raise ObsRequestError(kind, response.requestStatus.code, response.requestStatus.comment)
        return response.responseData or {}

    async def scene_names(self) -> list[str]:
        return [s["sceneName"] for s in reversed((await self("GetSceneList"))["scenes"])]

    async def input_names(self) -> list[str]:
        return sorted((i["inputName"] for i in (await self("GetInputList"))["inputs"]), key=str.casefold)

    async def media_names(self) -> list[str]:
        inputs = (await self("GetInputList"))["inputs"]
        return sorted((i["inputName"] for i in inputs if i.get("inputKind") in MEDIA_KINDS), key=str.casefold)

    async def source_names(self) -> list[str]:
        """Everything that can sit in a scene: sources and the scenes themselves (a scene in a scene)."""
        names = set()
        for scene in await self.scene_names():
            items = await self("GetSceneItemList", {"sceneName": scene})
            names.update(i["sourceName"] for i in items["sceneItems"])
        return sorted(names, key=str.casefold)

    async def filter_names(self) -> dict[str, dict[str, str]]:
        """source → {filter: filter}: the field gets a source picker first. Sources without filters are left out."""
        groups: dict[str, dict[str, str]] = {}
        for source in await self.scene_names() + await self.input_names():
            filters = (await self("GetSourceFilterList", {"sourceName": source})).get("filters", [])
            if filters:
                groups[source] = {f["filterName"]: f["filterName"] for f in filters}
        return groups

    async def scene_item_id(self, scene: str, source: str) -> int:
        return (await self("GetSceneItemId", {"sceneName": scene, "sourceName": source}))["sceneItemId"]

    async def item_in_scene(self, scene: str, source: str, visible: bool) -> int:
        """The source's item in the scene, shown or hidden: the one it has (his 12-12: Visible is for every scene
        of an Add source box, also one the source is in already, e.g. where Copy source made it), else a new one."""
        for item in (await self("GetSceneItemList", {"sceneName": scene})).get("sceneItems", []):
            if item.get("sourceName") == source:
                await self("SetSceneItemEnabled", {"sceneName": scene, "sceneItemId": item["sceneItemId"],
                                                   "sceneItemEnabled": visible})
                return item["sceneItemId"]
        made = await self("CreateSceneItem", {"sceneName": scene, "sourceName": source, "sceneItemEnabled": visible})
        return made["sceneItemId"]

    async def put_next_to(self, scene: str, item: int, template: int, under: bool = False) -> None:
        """Moves the item right above the template in the scene's list, or right under it (his 12-15: "an option
        to add the new source under or over the existing one. Default is over"). OBS counts from the bottom (0)
        and places the item after taking it out, so where it lands depends on whether it is above the template
        now (a new item starts on top) or below it (one the scene had already)."""
        at = (await self("GetSceneItemIndex", {"sceneName": scene, "sceneItemId": template}))["sceneItemIndex"]
        now = (await self("GetSceneItemIndex", {"sceneName": scene, "sceneItemId": item}))["sceneItemIndex"]
        above_now = now > at
        to = (at if above_now else at - 1) if under else (at + 1 if above_now else at)
        await self("SetSceneItemIndex", {"sceneName": scene, "sceneItemId": item, "sceneItemIndex": max(to, 0)})

    async def remove_input(self, name: str, missing_ok: bool = False) -> None:
        """Removes a source from OBS: first out of every scene and group it is in, then itself. His OBS 33.0.3
        (12-12) answered RemoveInput alone with ok and kept the source in a scene that wasn't shown, so its name
        stayed taken and the next Play video once with that name failed. missing_ok: no such source is fine."""
        found = False
        for scene in [s["sceneName"] for s in (await self("GetSceneList")).get("scenes", [])]:
            items = (await self("GetSceneItemList", {"sceneName": scene})).get("sceneItems", [])
            places = [(scene, items)]
            for group in (i["sourceName"] for i in items if i.get("isGroup")):
                inside = await self("GetGroupSceneItemList", {"sceneName": group})
                places.append((group, inside.get("sceneItems", [])))
            for where, inside in places:
                for item in inside:
                    if item["sourceName"] == name:
                        await self("RemoveSceneItem", {"sceneName": where, "sceneItemId": item["sceneItemId"]})
                        found = True
        try:
            await self("RemoveInput", {"inputName": name})
        except ObsRequestError as error:
            if error.code != NOT_FOUND or not (found or missing_ok):
                raise  # gone with its last scene item is fine; never there at all only when missing_ok
