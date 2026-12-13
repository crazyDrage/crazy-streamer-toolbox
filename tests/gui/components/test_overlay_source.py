import unittest
from unittest import mock

from streamer_toolbox.connections.obs.obs_new_source_actions import ObsNewSourceActions
from streamer_toolbox.connections.obs.obs_request_actions import ObsRequestActions
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.connections.obs.obs_scene_actions import ObsSceneActions
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.gui.components.overlay_source import OverlaySource
from tests.fakes.fake_obs_script import FakeObsScript


class TestOverlaySource(unittest.IsolatedAsyncioTestCase):
    """His round 84: Add to OBS refused when the source was in another scene already (OBS code 601)."""

    def build(self, responses: dict) -> None:
        self.obs = FakeObsScript({"GetVideoSettings": {"baseWidth": 1920, "baseHeight": 1080},
                                  "CreateInput": {"sceneItemId": 4}, "CreateSceneItem": {"sceneItemId": 9},
                                  **responses})
        actions = ActionRegistry()
        requests = ObsRequests(self.obs.call)
        for part in (ObsRequestActions(self.obs.call), ObsNewSourceActions(requests), ObsSceneActions(requests)):
            part.add_to(actions)
        self.source = OverlaySource(actions)
        patcher = mock.patch("streamer_toolbox.gui.components.overlay_source.ui.notify")
        self.notify = patcher.start()
        self.addCleanup(patcher.stop)

    async def test_a_new_source_is_made(self) -> None:
        self.build({"GetInputSettings": None})  # OBS: not found
        self.assertTrue(await self.source.add("Gaming", "toolbox alerts", "http://x/overlay"))
        self.assertEqual(self.obs.sent("CreateInput")[0]["inputName"], "toolbox alerts")
        self.assertEqual(self.obs.sent("CreateSceneItem"), [])

    async def test_one_in_another_scene_goes_into_this_scene_too(self) -> None:
        self.build({"GetInputSettings": {"inputKind": "browser_source", "inputSettings": {}},
                    "GetSceneItemId": None})  # not in this scene yet
        self.assertTrue(await self.source.add("Gaming", "toolbox alerts", "http://x/overlay"))
        self.assertEqual(self.obs.sent("CreateInput"), [])
        self.assertEqual(self.obs.sent("CreateSceneItem"), [
            {"sceneName": "Gaming", "sourceName": "toolbox alerts", "sceneItemEnabled": True}])
        self.assertIn("the same source", self.notify.call_args.args[0])

    async def test_already_in_this_scene_or_another_kind(self) -> None:
        self.build({"GetInputSettings": {"inputKind": "browser_source"}, "GetSceneItemId": {"sceneItemId": 2}})
        self.assertTrue(await self.source.add("Gaming", "toolbox alerts", "http://x/overlay"))
        self.assertEqual(self.obs.sent("CreateSceneItem"), [])
        self.build({"GetInputSettings": {"inputKind": "image_source"}})
        self.assertFalse(await self.source.add("Gaming", "toolbox alerts", "http://x/overlay"))
        self.assertIn("isn't a Browser source", self.notify.call_args.args[0])
        self.assertEqual(self.obs.sent("CreateInput"), [])


    async def test_a_widget_with_its_own_size_is_made_that_big(self) -> None:
        """His 12-12: the Browser source is as big as the widget, not the canvas."""
        self.build({"GetInputSettings": None})
        self.assertTrue(await self.source.add("Gaming", "toolbox widget hr", "http://x/overlay/widget/hr", (400, 150)))
        settings = self.obs.sent("CreateInput")[0]["inputSettings"]
        self.assertEqual((400, 150), (settings["width"], settings["height"]))
        self.assertEqual([], self.obs.sent("GetVideoSettings"))

    async def test_one_there_already_gets_the_widget_size(self) -> None:
        self.build({"GetInputSettings": {"inputKind": "browser_source",
                                         "inputSettings": {"width": 1920, "height": 1080}},
                    "GetSceneItemId": {"sceneItemId": 2}})
        self.assertTrue(await self.source.add("Gaming", "toolbox widget hr", "http://x/overlay/widget/hr", (400, 150)))
        self.assertEqual([{"inputName": "toolbox widget hr", "inputSettings": {"width": 400, "height": 150}}],
                         self.obs.sent("SetInputSettings"))
        self.assertIn("400 × 150", self.notify.call_args.args[0])

    async def test_the_sources_showing_the_page_get_its_size(self) -> None:
        """His 12-12: a size set in the widget editor goes to its Browser sources, any name or host."""
        self.build({"GetInputList": {"inputs": [{"inputName": "hr"}, {"inputName": "chat"}, {"inputName": "hr 2"},
                                                {"inputName": "same"}]},
                    "GetInputSettings": [
                        {"inputSettings": {"url": "http://localhost:8850/overlay/widget/heart_rate", "width": 1920}},
                        {"inputSettings": {"url": "http://127.0.0.1:8850/overlay/widget/chat_widget"}},
                        {"inputSettings": {"url": "http://127.0.0.1:8850/overlay/widget/heart_rate/?x=1"}},
                        {"inputSettings": {"url": "http://127.0.0.1:8850/overlay/widget/heart_rate", "width": 400,
                                           "height": 150}}]})
        changed = await self.source.fit("http://127.0.0.1:8850/overlay/widget/heart_rate", (400, 150))
        self.assertEqual(["hr", "hr 2"], changed)
        self.assertEqual({"inputKind": "browser_source"}, self.obs.sent("GetInputList")[0])
        self.assertEqual(["hr", "hr 2"], [data["inputName"] for data in self.obs.sent("SetInputSettings")])

    async def test_a_renamed_widgets_sources_show_its_new_address(self) -> None:
        """His 12-13: renaming a widget can update OBS; the source Add it to OBS made gets the new name too."""
        self.build({"GetInputList": {"inputs": [{"inputName": "toolbox widget chat"}, {"inputName": "other"},
                                                {"inputName": "my chat"}]},
                    "GetInputSettings": [
                        {"inputSettings": {"url": "http://127.0.0.1:8850/overlay/widget/chat"}},
                        {"inputSettings": {"url": "http://127.0.0.1:8850/overlay/widget/chat_2"}},
                        {"inputSettings": {"url": "http://localhost:8850/overlay/widget/chat/?x=1"}}]})
        changed = await self.source.move("http://127.0.0.1:8850/overlay/widget/chat",
                                         "http://127.0.0.1:8850/overlay/widget/chatbox",
                                         "toolbox widget chat", "toolbox widget chatbox")
        self.assertEqual(["toolbox widget chatbox", "my chat"], changed)
        self.assertEqual(["http://127.0.0.1:8850/overlay/widget/chatbox", "http://localhost:8850/overlay/widget/chatbox?x=1"],
                         [data["inputSettings"]["url"] for data in self.obs.sent("SetInputSettings")])
        self.assertEqual([{"inputName": "toolbox widget chat", "newInputName": "toolbox widget chatbox"}],
                         self.obs.sent("SetInputName"))

    async def test_no_obs_is_none(self) -> None:
        self.build({"GetInputList": None})
        self.assertIsNone(await self.source.fit("http://127.0.0.1:8850/overlay/widget/hr", (400, 150)))


if __name__ == "__main__":
    unittest.main()
