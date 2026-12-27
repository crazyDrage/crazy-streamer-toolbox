from typing import Any

from streamer_toolbox.connections.obs.boxes.obs_media_playback_shared import fitted_like, with_file_size
from streamer_toolbox.connections.obs.boxes.obs_scene_box import ObsSceneBox
from streamer_toolbox.connections.obs.obs_placement import ObsPlacement
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.data.box_value import to_bool


class AddSourceToScene(ObsSceneBox):
    """His 12-12: "we need to split `OBS · Add source to scenes`, to have one for single and one for multiple. It
    it getting confusing otherwise". This one: one scene, typed or picked, and where the source goes in it (like a
    template source, or a place of its own, like Place source)."""

    name = "add_source_to_scene"
    label = "Add source to a scene"
    help = "Puts a source that already exists into one more scene: the same source, not a copy, so a video goes " \
           "on playing when the scene changes. Right above (or under) a template source in its place and size, or at a " \
           "place you set up. Already in that scene: no second one, Visible and the place are set on the one it has. " \
           "For many scenes at once: Spread source over scenes. Take out of scenes takes it out again"
    group = "Scenes"
    labels = {"place_like": "Place like source", "under": "Under, not over"}
    editors = {"place": "obs_placement"}
    hints = {"source": "the source to add, e.g. clip-player",
             "place_like": "a source in that scene: it goes right above it, fitted into its place and size",
             "under": "on: right under the Place like source; off: right above it",
             "place": "or a place of its own (wins over Place like source); empty = where OBS puts it"}
    outputs = {"scene": "text", "source": "text", "item_id": "number"}

    def __init__(self, requests: ObsRequests) -> None:
        super().__init__(requests)
        self.options = {"scene": self._requests.scene_names, "source": self._requests.source_names,
                        "place_like": self._requests.source_names}

    async def run(self, scene: str, source: str, visible: bool = True, place_like: str = "", under: bool = False,
                  place: Any = "") -> dict[str, Any]:
        scene, source, template = (str(v or "").strip() for v in (scene, source, place_like))
        if not scene or not source:
            raise ValueError("which scene and which source?")
        template_id = await self._requests.scene_item_id(scene, template) if template else None
        item = await self._requests.item_in_scene(scene, source, to_bool(visible))
        if place not in (None, ""):
            await self._requests("SetSceneItemTransform", {"sceneName": scene, "sceneItemId": item,
                                                           "sceneItemTransform": ObsPlacement.from_value(
                                                               place).to_transform()})
        elif template_id is not None:
            now = await self._requests("GetSceneItemTransform", {"sceneName": scene, "sceneItemId": template_id})
            await self._requests("SetSceneItemTransform", {"sceneName": scene, "sceneItemId": item,
                                                           "sceneItemTransform": fitted_like(await with_file_size(
                                                               self._requests, template,
                                                               now.get("sceneItemTransform", {})))})
        if template_id is not None:  # right above the template, or right under it (his 12-15)
            await self._requests.put_next_to(scene, item, template_id, to_bool(under))
        return {"scene": scene, "source": source, "item_id": item}
