import unittest

import simpleobsws

from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.connections.obs.obs_scene_actions import ObsSceneActions
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from tests.fakes.fake_obs_script import FakeObsScript


class TestObsAddSourceToScenes(unittest.IsolatedAsyncioTestCase):
    """His round 83: the same source into every scene a template is in, and out again at the end."""

    def setUp(self) -> None:
        self.obs = FakeObsScript({
            "CreateSceneItem": [{"sceneItemId": 11}, {"sceneItemId": 12}],
            "GetSceneItemId": {"sceneItemId": 5},
            "GetSceneItemTransform": {"sceneItemTransform": {"positionX": 100.0, "positionY": 50.0, "scaleX": 0.5,
                                                             "scaleY": 0.5, "width": 960.0,
                                                             "boundsType": "OBS_BOUNDS_NONE", "boundsWidth": 0.0}},
            "GetSceneItemIndex": [{"sceneItemIndex": 2}, {"sceneItemIndex": 9}] * 4})  # template, then the new one
        self.actions = ActionRegistry()
        ObsSceneActions(ObsRequests(self.obs.call)).add_to(self.actions)

    async def test_into_every_scene_of_the_template_right_above_it(self) -> None:
        added = await self.actions.run("obs.add_source_to_scenes", source="clip-player", places=[
            {"scene": "Gaming", "source": "so-event", "visible": False, "item_id": 3},
            {"scene": "Just_chatting", "source": "so-event"}])
        self.assertEqual(added, [{"scene": "Gaming", "source": "clip-player", "item_id": 11},
                                 {"scene": "Just_chatting", "source": "clip-player", "item_id": 12}])
        self.assertEqual(self.obs.sent("CreateSceneItem"), [
            {"sceneName": "Gaming", "sourceName": "clip-player", "sceneItemEnabled": True},
            {"sceneName": "Just_chatting", "sourceName": "clip-player", "sceneItemEnabled": True}])
        self.assertEqual(self.obs.sent("GetSceneItemId"), [{"sceneName": "Just_chatting", "sourceName": "so-event"}])
        self.assertEqual(self.obs.sent("SetSceneItemTransform")[0], {
            "sceneName": "Gaming", "sceneItemId": 11,
            "sceneItemTransform": {"positionX": 100.0, "positionY": 50.0, "scaleX": 0.5, "scaleY": 0.5}})
        self.assertEqual(self.obs.sent("SetSceneItemIndex"), [
            {"sceneName": "Gaming", "sceneItemId": 11, "sceneItemIndex": 3},
            {"sceneName": "Just_chatting", "sceneItemId": 12, "sceneItemIndex": 3}])

    async def test_a_scene_name_and_without_placing(self) -> None:
        added = await self.actions.run("obs.add_source_to_scenes", source="clip-player", places="Gaming",
                                       visible="false")
        self.assertEqual(added, [{"scene": "Gaming", "source": "clip-player", "item_id": 11}])
        self.assertEqual(self.obs.sent("CreateSceneItem")[0]["sceneItemEnabled"], False)
        self.assertEqual(self.obs.sent("SetSceneItemTransform"), [])
        await self.actions.run("obs.add_source_to_scenes", source="clip-player", like="false",
                               places=[{"scene": "Gaming", "source": "so-event"}])
        self.assertEqual(self.obs.sent("SetSceneItemTransform"), [])
        with self.assertRaisesRegex(ValueError, "needs a scene"):
            await self.actions.run("obs.add_source_to_scenes", source="clip-player", places=[{"source": "x"}])
        with self.assertRaisesRegex(ValueError, "which source"):
            await self.actions.run("obs.add_source_to_scenes", source="", places="Gaming")

    async def test_place_like_source_names_the_template_and_fits_into_its_size(self) -> None:
        # his 12-09: "`OBS · Add source to scenes` has the same problem as `OBS · Play video once` had"; his flow
        # gives places that name the clip itself, the template's name went into the yes/no field
        self.obs.responses["GetSceneItemTransform"] = {"sceneItemTransform": {
            "positionX": 100.0, "positionY": 50.0, "rotation": 0.0, "alignment": 5, "scaleX": 0.5, "scaleY": 0.5,
            "width": 640.0, "height": 360.0, "boundsType": "OBS_BOUNDS_NONE", "boundsWidth": 0.0}}
        await self.actions.run("obs.add_source_to_scenes", source="so_clip_abc", like="so_clip",
                               place_like="so_clip", places=[{"scene": "Gaming", "source": "so_clip_abc",
                                                              "item_id": 9}])
        self.assertEqual(self.obs.sent("GetSceneItemId"), [{"sceneName": "Gaming", "sourceName": "so_clip"}])
        self.assertEqual(self.obs.sent("SetSceneItemTransform"), [{"sceneName": "Gaming", "sceneItemId": 11,
                                                                   "sceneItemTransform": {
            "positionX": 100.0, "positionY": 50.0, "rotation": 0.0, "alignment": 5,
            "boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsWidth": 640.0, "boundsHeight": 360.0}}])
        self.assertEqual(self.obs.sent("GetSceneItemIndex"), [{"sceneName": "Gaming", "sceneItemId": 5},
                                                               {"sceneName": "Gaming", "sceneItemId": 11}])
        self.assertEqual(self.obs.sent("SetSceneItemIndex")[0]["sceneItemIndex"], 3)

    async def test_it_is_never_placed_like_itself(self) -> None:
        await self.actions.run("obs.add_source_to_scenes", source="so_clip_abc",
                               places=[{"scene": "Gaming", "source": "so_clip_abc"}])
        self.assertEqual((self.obs.sent("SetSceneItemTransform"), self.obs.sent("SetSceneItemIndex")), ([], []))

    async def test_take_out_keeps_the_source(self) -> None:
        taken = await self.actions.run("obs.take_out_of_scenes", places=[
            {"scene": "Gaming", "source": "clip-player", "item_id": 11},
            {"scene": "Just_chatting", "source": "clip-player"}])
        self.assertEqual(taken, 2)
        self.assertEqual(self.obs.sent("RemoveSceneItem"), [{"sceneName": "Gaming", "sceneItemId": 11},
                                                           {"sceneName": "Just_chatting", "sceneItemId": 5}])
        self.assertNotIn("RemoveInput", self.obs.kinds())
        with self.assertRaisesRegex(ValueError, "needs a scene and a source"):
            await self.actions.run("obs.take_out_of_scenes", places=["Gaming"])


    async def test_visible_is_for_every_scene_also_where_the_source_is_already(self) -> None:
        """His 12-12 flow: Copy source made a hidden copy in desktop (the template is hidden); the whole list of
        Sources in scenes then shows it there too, with no second one, and adds it to the other scene."""
        lists = {"desktop": [{"sourceName": "pic_1", "sceneItemId": 9}], "Just_chatting": []}
        call = self.obs.call

        async def answer(request, timeout=15):
            if request.requestType == "GetSceneItemList":
                self.obs.responses["GetSceneItemList"] = {"sceneItems": lists[request.requestData["sceneName"]]}
            return await call(request, timeout)

        self.actions = ActionRegistry()
        ObsSceneActions(ObsRequests(answer)).add_to(self.actions)
        added = await self.actions.run("obs.add_source_to_scenes", source="pic_1", places=[
            {"scene": "desktop", "source": "pic", "item_id": 3}, {"scene": "Just_chatting", "source": "pic"}])
        self.assertEqual(added, [{"scene": "desktop", "source": "pic_1", "item_id": 9},
                                 {"scene": "Just_chatting", "source": "pic_1", "item_id": 11}])
        self.assertEqual(self.obs.sent("SetSceneItemEnabled"),
                         [{"sceneName": "desktop", "sceneItemId": 9, "sceneItemEnabled": True}])
        self.assertEqual(self.obs.sent("CreateSceneItem"),
                         [{"sceneName": "Just_chatting", "sourceName": "pic_1", "sceneItemEnabled": True}])

    async def test_a_source_that_is_gone_says_so(self) -> None:
        """His 12-13: the Play video once source was removed (the clip never started in a scene that wasn't live);
        OBS answered CreateSceneItem with 700 and nothing more."""
        call = self.obs.call

        async def answer(request, timeout=15):
            if request.requestType == "CreateSceneItem":
                return simpleobsws.RequestResponse("CreateSceneItem", simpleobsws.RequestStatus(
                    False, 700, "Failed to create the scene item."))
            return await call(request, timeout)

        self.actions = ActionRegistry()
        ObsSceneActions(ObsRequests(answer)).add_to(self.actions)
        with self.assertRaisesRegex(RuntimeError, "'clip_ab12' into scene 'Gaming': the source isn't in OBS.*live"):
            await self.actions.run("obs.add_source_to_scenes", source="clip_ab12", places="Gaming")
        self.obs.responses["CreateSceneItem"] = None  # 600: not there at all
        ObsSceneActions(ObsRequests(self.obs.call)).add_to(actions := ActionRegistry())
        with self.assertRaisesRegex(RuntimeError, "isn't in OBS"):
            await actions.run("obs.add_source_to_scenes", source="clip_ab12", places="Gaming")


if __name__ == "__main__":
    unittest.main()
