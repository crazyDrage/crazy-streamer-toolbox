import unittest

from streamer_toolbox.connections.vtube_studio.boxes.set_item_scene import SetItemScene


class TestSetItemScene(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.showing: list[dict] = []  # items in the scene: {"instanceID", "sceneName"}
        self.pressed: list[str] = []
        self.unloaded: list[str] = []

        async def request(kind: str, data: dict | None = None) -> dict:
            if kind == "HotkeysInCurrentModelRequest":
                return {"availableHotkeys": [
                    {"type": "ToggleItemScene", "file": "human_cat_ears", "hotkeyID": "h1", "name": "human_cat_ears"},
                    {"type": "ToggleItemScene", "file": "pat_human", "hotkeyID": "h2", "name": "pat"},
                    {"type": "ToggleExpression", "file": "Wing.exp3.json", "hotkeyID": "h3", "name": "Wing"}]}
            if kind == "ItemListRequest":
                return {"itemInstancesInScene": list(self.showing)}
            if kind == "HotkeyTriggerRequest":
                self.pressed.append(data["hotkeyID"])
                return {}
            if kind == "ItemUnloadRequest":
                self.assertTrue(data["allowUnloadingItemsLoadedByUserOrOtherPlugins"])
                self.unloaded += data["instanceIDs"]
                self.showing = [i for i in self.showing if i["instanceID"] not in data["instanceIDs"]]
                return {}
            raise AssertionError(kind)
        self.request = request
        self.box = SetItemScene(request)

    def show(self, scene: str, *ids: str) -> None:
        self.showing += [{"instanceID": i, "sceneName": scene} for i in ids]

    async def test_on_presses_its_hotkey_only_when_it_has_to_change(self) -> None:
        """His 12-07 (save / load from chat); SAMMI's load pressed each scene's hotkey when it had to change."""
        self.assertEqual(["human_cat_ears", "pat_human"], await self.box.scenes())
        self.assertEqual({"changed": True}, await self.box.run("pat_human", True))
        self.assertEqual(["h2"], self.pressed)  # by its file, not its hotkey's name ("pat")
        self.show("pat_human", "p1")
        self.assertEqual({"changed": False}, await self.box.run("pat_human", "true"))
        self.assertEqual({"changed": False}, await self.box.run("human_cat_ears", False))
        self.assertEqual(["h2"], self.pressed)
        with self.assertRaisesRegex(ValueError, "no \"Toggle item scene\" hotkey"):
            await self.box.run("Wing.exp3.json", True)

    async def test_off_takes_its_items_out_without_a_hotkey(self) -> None:
        """His 12-08: "to not have to use an hotkey to set the scene on/off", and names not in the list."""
        self.show("pat_human", "p1")
        self.show("typed_scene_without_hotkey", "t1", "t2")
        self.show("", "loose")
        self.assertEqual({"changed": True}, await self.box.run("typed_scene_without_hotkey", "false"))
        self.assertEqual(["t1", "t2"], self.unloaded)
        self.assertEqual({"changed": True}, await self.box.run("pat_human", False))
        self.assertEqual([], self.pressed)
        self.assertEqual(["loose"], [i["instanceID"] for i in self.showing])


if __name__ == "__main__":
    unittest.main()
