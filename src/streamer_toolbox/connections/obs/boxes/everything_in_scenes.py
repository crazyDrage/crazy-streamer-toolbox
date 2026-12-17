from typing import Any

from streamer_toolbox.connections.obs.boxes.obs_scene_box import ObsSceneBox


class EverythingInScenes(ObsSceneBox):
    """His 12-15: "split the box into all and one given": Where is a source with its source left empty, as a
    box of its own (a picked source couldn't be emptied again in the form)."""

    name = "all_sources_in_scenes"
    label = "Everything in all scenes"
    help = "Every source in every scene: a list of {scene, source, visible, item_id}, one per source and scene " \
           "(also inside a group), top first. Show / hide sources takes the list. For one source: Where is a " \
           "source"
    group = "Scenes"

    async def run(self) -> list[dict[str, Any]]:
        return await self.scene_item_pairs()
