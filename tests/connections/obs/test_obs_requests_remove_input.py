import unittest

from streamer_toolbox.connections.obs.obs_request_error import ObsRequestError
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from tests.fakes.fake_obs_script import FakeObsScript

LURK = "toolbox_lurk_command_animation"


class TestObsRequestsRemoveInput(unittest.IsolatedAsyncioTestCase):
    """His 12-12: lurk_animation broke the second time. His OBS (33.0.3) said ok to RemoveInput and kept the source
    in a scene that wasn't shown, so the name stayed taken; taking it out of the scenes first removed it."""

    async def test_it_leaves_every_scene_and_group_first(self) -> None:
        obs = FakeObsScript({
            "GetSceneList": {"scenes": [{"sceneName": "Just_chatting"}, {"sceneName": "desktop"}]},
            "GetSceneItemList": [
                {"sceneItems": [{"sourceName": LURK, "sceneItemId": 125}, {"sourceName": "cam", "sceneItemId": 1}]},
                {"sceneItems": [{"sourceName": "overlays", "sceneItemId": 7, "isGroup": True}]}],
            "GetGroupSceneItemList": {"sceneItems": [{"sourceName": LURK, "sceneItemId": 3}]},
            "RemoveInput": None})  # gone with its last scene item
        await ObsRequests(obs.call).remove_input(LURK)
        self.assertEqual([{"sceneName": "Just_chatting", "sceneItemId": 125},
                          {"sceneName": "overlays", "sceneItemId": 3}], obs.sent("RemoveSceneItem"))
        self.assertEqual("RemoveInput", obs.kinds()[-1])

    async def test_a_source_that_isnt_there_fails_unless_that_is_fine(self) -> None:
        obs = FakeObsScript({"GetSceneList": {"scenes": []}, "RemoveInput": None})
        with self.assertRaisesRegex(ObsRequestError, "OBS code 600"):
            await ObsRequests(obs.call).remove_input("typo")
        await ObsRequests(obs.call).remove_input("typo", missing_ok=True)


if __name__ == "__main__":
    unittest.main()
