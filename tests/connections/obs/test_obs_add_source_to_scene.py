import unittest

from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.connections.obs.obs_scene_actions import ObsSceneActions
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from tests.fakes.fake_obs_script import FakeObsScript


class TestObsAddSourceToScene(unittest.IsolatedAsyncioTestCase):
    """His 12-12: one box for one scene, one for many ("it is getting confusing otherwise")."""

    def setUp(self) -> None:
        self.obs = FakeObsScript({
            "CreateSceneItem": {"sceneItemId": 21},
            "GetSceneItemId": {"sceneItemId": 5},
            "GetSceneItemTransform": {"sceneItemTransform": {"positionX": 100.0, "positionY": 50.0, "scaleX": 0.5,
                                                             "scaleY": 0.5, "width": 960.0,
                                                             "boundsType": "OBS_BOUNDS_NONE", "boundsWidth": 0.0}},
            "GetSceneItemIndex": [{"sceneItemIndex": 2}, {"sceneItemIndex": 9}] * 4})  # template, then the new one
        self.actions = ActionRegistry()
        ObsSceneActions(ObsRequests(self.obs.call)).add_to(self.actions)

    async def test_into_one_scene_where_obs_puts_it(self) -> None:
        added = await self.actions.run("obs.add_source_to_scene", scene=" desktop ", source="lurk")
        self.assertEqual({"scene": "desktop", "source": "lurk", "item_id": 21}, added)
        self.assertEqual([{"sceneName": "desktop", "sourceName": "lurk", "sceneItemEnabled": True}],
                         self.obs.sent("CreateSceneItem"))
        self.assertEqual([], self.obs.sent("SetSceneItemTransform"))

    async def test_right_above_a_template_in_its_place(self) -> None:
        await self.actions.run("obs.add_source_to_scene", scene="desktop", source="lurk", place_like="so-event")
        self.assertEqual(21, self.obs.sent("SetSceneItemTransform")[0]["sceneItemId"])
        self.assertEqual([{"sceneName": "desktop", "sceneItemId": 21, "sceneItemIndex": 3}],
                         self.obs.sent("SetSceneItemIndex"))

    async def test_right_under_a_template_with_under_on(self) -> None:
        """His 12-15: "Default is over (empty or false), true is under"."""
        await self.actions.run("obs.add_source_to_scene", scene="desktop", source="lurk", place_like="so-event",
                               under="true")
        self.assertEqual([{"sceneName": "desktop", "sceneItemId": 21, "sceneItemIndex": 2}],
                         self.obs.sent("SetSceneItemIndex"))

    async def test_at_a_place_of_its_own(self) -> None:
        place = {"x": 1280.0, "y": 0.0, "width": 640.0, "height": 360.0, "rotation": 0.0, "alignment": 5,
                 "scene": "desktop"}
        await self.actions.run("obs.add_source_to_scene", scene="desktop", source="lurk", place=place)
        transform = self.obs.sent("SetSceneItemTransform")[0]["sceneItemTransform"]
        self.assertEqual((1280.0, 640.0), (transform["positionX"], transform["boundsWidth"]))

    async def test_no_scene_says_so(self) -> None:
        with self.assertRaisesRegex(ValueError, "which scene"):
            await self.actions.run("obs.add_source_to_scene", scene="", source="lurk")


    async def test_already_in_the_scene_it_gets_visible_and_its_place_not_a_second_one(self) -> None:
        """His 12-12: Visible is for every scene, also one the source is in already (a hidden copy)."""
        self.obs.responses["GetSceneItemList"] = {"sceneItems": [{"sourceName": "lurk", "sceneItemId": 7}]}
        added = await self.actions.run("obs.add_source_to_scene", scene="desktop", source="lurk",
                                       place_like="lurk_spot")
        self.assertEqual({"scene": "desktop", "source": "lurk", "item_id": 7}, added)
        self.assertEqual([], self.obs.sent("CreateSceneItem"))
        self.assertEqual([{"sceneName": "desktop", "sceneItemId": 7, "sceneItemEnabled": True}],
                         self.obs.sent("SetSceneItemEnabled"))
        self.assertEqual(7, self.obs.sent("SetSceneItemTransform")[0]["sceneItemId"])


if __name__ == "__main__":
    unittest.main()
