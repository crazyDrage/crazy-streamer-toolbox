import unittest

from streamer_toolbox.connections.vtube_studio.boxes.all_item_scenes_off import AllItemScenesOff
from streamer_toolbox.connections.vtube_studio.boxes.get_active_item_scenes import GetActiveItemScenes
from streamer_toolbox.connections.vtube_studio.boxes.get_item_scenes import GetItemScenes


class TestItemSceneLists(unittest.IsolatedAsyncioTestCase):
    """Get item scenes, Get active item scenes and All item scenes off (his 12-07 / 12-08)."""

    def setUp(self) -> None:
        self.showing = [{"instanceID": "p1", "sceneName": "pat_human"}, {"instanceID": "e1", "sceneName": "ears"},
                        {"instanceID": "e2", "sceneName": "ears"}, {"instanceID": "x", "sceneName": ""}]
        self.unloaded: list[list[str]] = []

        async def request(kind: str, data: dict | None = None) -> dict:
            if kind == "HotkeysInCurrentModelRequest":
                return {"availableHotkeys": [
                    {"type": "ToggleItemScene", "file": "pat_human", "name": "pat"},
                    {"type": "ToggleItemScene", "file": "human_cat_ears", "name": "ears"},
                    {"type": "ToggleItemScene", "file": "pat_human", "name": "pat again"},
                    {"type": "ToggleItemScene", "file": "", "name": "no scene picked"},
                    {"type": "ToggleExpression", "file": "Wing.exp3.json", "name": "Wing"}]}
            if kind == "ItemListRequest":
                return {"itemInstancesInScene": list(self.showing)}
            if kind == "ItemUnloadRequest":
                self.assertTrue(data["allowUnloadingItemsLoadedByUserOrOtherPlugins"])
                self.unloaded.append(data["instanceIDs"])
                self.showing = [i for i in self.showing if i["instanceID"] not in data["instanceIDs"]]
                return {}
            raise AssertionError(kind)
        self.request = request

    async def test_get_item_scenes_gives_the_scenes_with_a_hotkey(self) -> None:
        """His 12-08: "just list the item scenes with hotkeys"; he loops through them."""
        self.assertEqual({"scenes": ["human_cat_ears", "pat_human"]}, await GetItemScenes(self.request).run())

    async def test_get_active_item_scenes_gives_the_scenes_showing(self) -> None:
        self.assertEqual({"scenes": ["pat_human", "ears"]}, await GetActiveItemScenes(self.request).run())

    async def test_all_off_takes_out_every_scene_item_and_leaves_loose_items(self) -> None:
        """His 12-08: "add a `all off` box for item scenes"."""
        self.assertEqual({"scenes": ["pat_human", "ears"]}, await AllItemScenesOff(self.request).run())
        self.assertEqual([["p1", "e1", "e2"]], self.unloaded)
        self.assertEqual({"scenes": []}, await AllItemScenesOff(self.request).run())
        self.assertEqual(1, len(self.unloaded))  # nothing on: nothing asked
        self.assertEqual(["x"], [i["instanceID"] for i in self.showing])


if __name__ == "__main__":
    unittest.main()
