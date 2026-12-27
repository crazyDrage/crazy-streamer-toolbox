from typing import Any

from streamer_toolbox.connections.obs.boxes.obs_media_playback_shared import fitted_like, with_file_size
from streamer_toolbox.connections.obs.boxes.obs_scene_box import ObsSceneBox
from streamer_toolbox.connections.obs.obs_request_error import ObsRequestError
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.data.box_value import to_bool, to_list


GONE = (600, 700)  # obs-websocket ResourceNotFound, ResourceCreationFailed (a removed source)


class AddSourceToScenes(ObsSceneBox):
    """His round 83: one source (the same one, so a video doesn't start again on a scene switch) into every scene
    a template source is in, where the template is; Take out of scenes cleans it up at the end. His 12-09 ("has the
    same problem as `OBS · Play video once` had"): Place like source names the template itself (in every scene),
    and the source is fitted into the template's box like Play video once does, not given its scale. His 12-12:
    one scene is Add source to scene now ("it is getting confusing otherwise"); a scene's name still works here, so
    flows made before keep working."""

    name = "add_source_to_scenes"
    label = "Spread source over scenes"
    help = "Puts a source that already exists into many scenes at once: the same source, not a copy, so a video " \
           "goes on playing when the scene changes. Give it the list Where is a source makes of a template: it " \
           "goes right above (or under) the template in each scene, in its place and size. For one scene: Add source to " \
           "a scene. A scene that has the source already gets no second one: Visible and the place are set on the " \
           "one it has. Gives the list of where it is now (Take out of scenes takes it)"
    group = "Scenes"
    labels = {"places": "Where", "like": "Place like each one", "place_like": "Place like source",
              "under": "Under, not over"}
    hints = {"source": "the source to add, e.g. clip-player",
             "places": "a list of {scene, source}, e.g. from Where is a source of a template",
             "like": "on: right above the source each place names, in its place and size",
             "place_like": "the template: in every scene it goes right above this source, fitted into its place "
                           "and size (wins over the places' own source). Empty = the places' source, when Place "
                           "like each one is on",
             "under": "on: right under the source it is placed like; off: right above it",
             "visible": "shown or hidden in every scene of the list, also where the source is already"}

    def __init__(self, requests: ObsRequests) -> None:
        super().__init__(requests)
        self.options = {"source": self._requests.source_names, "place_like": self._requests.source_names}

    async def run(self, source: str, places: Any, visible: bool = True, like: bool = True,
                  place_like: str = "", under: bool = False) -> list[dict[str, Any]]:
        source = str(source or "").strip()
        if not source:
            raise ValueError("which source to add?")
        added = []
        for place in _places(places):
            new = await _item_in_scene(self._requests, place["scene"], source, visible)
            template = _template(place, source, like, place_like)
            if template:
                known = place.get("item_id") if template == place.get("source") else None  # the template's id
                await self._place_like(place["scene"], template, known, new, to_bool(under))
            added.append({"scene": place["scene"], "source": source, "item_id": new})
        return added

    async def _place_like(self, scene: str, template: str, item: Any, new: int, under: bool) -> None:
        """The template's place, fitted into its size, and right above it (under: right under it). `item`: the template's id when the place
        gave it (Sources in scenes does)."""
        if not isinstance(item, int):
            item = await self._requests.scene_item_id(scene, template)
        now = (await self._requests("GetSceneItemTransform", {"sceneName": scene, "sceneItemId": item}))
        await self._requests("SetSceneItemTransform", {"sceneName": scene, "sceneItemId": new,
                                                       "sceneItemTransform": fitted_like(await with_file_size(
                                                           self._requests, template,
                                                           now.get("sceneItemTransform", {})))})
        await self._requests.put_next_to(scene, new, item, under)


async def _item_in_scene(requests: ObsRequests, scene: str, source: str, visible: Any) -> int:
    """His 12-13 (OBS - play twitch clip): Play video once (not waited for) had played in a scene that wasn't
    live, the clip never started and its source was removed; OBS then only said "Failed to create the scene item"
    (code 700). Gone (600) or that: say what probably happened."""
    try:
        return await requests.item_in_scene(scene, source, to_bool(visible))
    except ObsRequestError as error:
        if error.code not in GONE:
            raise
        raise RuntimeError(f"couldn't put {source!r} into scene {scene!r}: the source isn't in OBS (any more). A "
                           "Play video once removes its source when the video is over, or when it didn't start "
                           "within 10 s: a video only plays in a scene that is live now. "
                           f"OBS said: {error}") from error


def _template(place: dict[str, Any], source: str, like: Any, place_like: Any) -> str:
    """Which source in this scene it goes like: Place like source, else the place's own source (Place like each
    one on); never the source it adds itself (a list of where it was added names it)."""
    named = str(place_like or "").strip()
    if named:
        return named if named != source else ""
    own = str(place.get("source") or "").strip()
    return own if own and own != source and to_bool(like) else ""


def _places(places: Any) -> list[dict[str, Any]]:
    """{scene, source} dicts; a scene's name (or a list of them) is a scene without a template."""
    if isinstance(places, dict):
        items = [places]
    elif isinstance(places, str) and places.strip() and not places.strip().startswith("["):
        items = [places]
    else:
        items = to_list(places)
    out = [{"scene": p.strip()} if isinstance(p, str) and p.strip() else p for p in items]
    for place in out:
        if not isinstance(place, dict) or not place.get("scene"):
            raise ValueError(f"each one needs a scene, like {{\"scene\": \"Gaming\", \"source\": \"so-event\"}} or "
                             f"\"Gaming\", not {place!r}")
    return out
