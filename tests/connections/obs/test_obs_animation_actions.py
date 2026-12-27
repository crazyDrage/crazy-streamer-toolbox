import unittest

from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.obs_animation_actions import ObsAnimationActions
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from tests.fakes.fake_animation_clock import FakeAnimationClock
from tests.fakes.fake_obs_script import FakeObsScript

TRANSFORM = {"positionX": 100.0, "positionY": 50.0, "rotation": 350.0, "scaleX": 0.5, "scaleY": 0.5,
             "sourceWidth": 1920.0, "sourceHeight": 1080.0, "width": 960.0, "height": 540.0,
             "cropLeft": 0, "cropTop": 0, "cropRight": 0, "cropBottom": 0, "boundsType": "OBS_BOUNDS_NONE",
             "boundsWidth": 0.0, "boundsHeight": 0.0}


class TestObsAnimationActions(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.obs = FakeObsScript({
            "GetSceneItemId": {"sceneItemId": 7},
            "GetSceneItemTransform": {"sceneItemTransform": dict(TRANSFORM)},
            "GetInputVolume": {"inputVolumeMul": 1.0},
            "GetSourceFilter": {"filterKind": "color_filter_v2", "filterSettings": {"opacity": 1.0, "size": 4,
                                                                                    "color_add": 0}},
            "GetSourceFilterDefaultSettings": {"defaultFilterSettings": {"brightness": 0.0, "opacity": 1.0,
                                                                         "on": True}},
            "GetSourceFilterList": {"filters": [{"filterName": "fade"}]},
            "GetSceneList": {"scenes": [{"sceneName": "desk"}]},
            "GetInputList": {"inputs": [{"inputName": "cam"}]}})
        clock = FakeAnimationClock()
        self.actions = ActionRegistry()
        ObsAnimationActions(ObsRequests(self.obs.call), ObsAnimator(fps=10, clock=clock, sleep=clock.sleep)) \
            .add_to(self.actions)

    def transforms(self) -> list[dict]:
        return [d["sceneItemTransform"] for d in self.obs.sent("SetSceneItemTransform")]

    async def test_position_to_and_by(self) -> None:
        self.assertEqual(await self.actions.run("obs.animate_source_position", scene="desk", source="cam", x=300,
                                                seconds=1, smooth="steady"), {"x": 300.0, "y": 50.0})
        sent = self.transforms()
        self.assertEqual(sent[0], {"positionX": 100.0, "positionY": 50.0})
        self.assertEqual(sent[-1], {"positionX": 300.0, "positionY": 50.0})
        self.assertEqual(len(sent), 11)
        self.assertEqual(await self.actions.run("obs.animate_source_position", scene="desk", source="cam",
                                                x=-1920, by=True, seconds=0), {"x": -1820.0, "y": 50.0})
        self.assertEqual(await self.actions.run("obs.animate_source_position", scene="desk", source="cam", y=0,
                                                from_x=10, from_y=20, seconds=0), {"x": 10.0, "y": 0.0})

    async def test_size_by_scale_keeps_the_shape(self) -> None:
        answer = await self.actions.run("obs.animate_source_size", scene="desk", source="cam", width=1920, seconds=0)
        self.assertEqual(answer, {"width": 1920.0, "height": 1080.0})
        self.assertEqual(self.transforms()[-1], {"scaleX": 1.0, "scaleY": 1.0})

    async def test_size_counts_the_crop(self) -> None:
        # OBS's own width leaves the crop out (his OBS 33): 1920 - 960 cropped, at 0.5 = 480 shown, not 960
        self.obs.responses["GetSceneItemTransform"] = {"sceneItemTransform": {**TRANSFORM, "cropRight": 960}}
        answer = await self.actions.run("obs.animate_source_size", scene="desk", source="cam", width=960, seconds=0)
        self.assertEqual(answer, {"width": 960.0, "height": 1080.0})  # the shape it shows: 960 x 1080 cropped
        self.assertEqual(self.transforms()[-1], {"scaleX": 1.0, "scaleY": 1.0})

    async def test_size_with_bounds_changes_the_box(self) -> None:
        self.obs.responses["GetSceneItemTransform"] = {"sceneItemTransform": {
            **TRANSFORM, "boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsWidth": 400.0, "boundsHeight": 300.0}}
        await self.actions.run("obs.animate_source_size", scene="desk", source="cam", height=150, seconds=0)
        self.assertEqual(self.transforms()[-1], {"boundsWidth": 200.0, "boundsHeight": 150.0})

    async def test_size_refusals(self) -> None:
        with self.assertRaisesRegex(ValueError, "which size"):
            await self.actions.run("obs.animate_source_size", scene="desk", source="cam")
        self.obs.responses["GetSceneItemTransform"] = {"sceneItemTransform": {**TRANSFORM, "sourceWidth": 0.0,
                                                                              "sourceHeight": 0.0}}
        with self.assertRaisesRegex(ValueError, "no size yet"):
            await self.actions.run("obs.animate_source_size", scene="desk", source="cam", width=10)

    async def test_crop_whole_pixels_and_empty_sides_stay(self) -> None:
        answer = await self.actions.run("obs.animate_source_crop", scene="desk", source="cam", right=1920,
                                        seconds=1, smooth="slow end")
        self.assertEqual(answer, {"left": 0, "top": 0, "right": 1920, "bottom": 0})
        sent = self.transforms()
        self.assertTrue(all(isinstance(v, int) for t in sent for v in t.values()))
        self.assertEqual(sent[-1], {"cropLeft": 0, "cropTop": 0, "cropRight": 1920, "cropBottom": 0})
        with self.assertRaisesRegex(ValueError, "below 0"):
            await self.actions.run("obs.animate_source_crop", scene="desk", source="cam", left=-5)

    async def test_rotation_spins_through_360(self) -> None:
        answer = await self.actions.run("obs.animate_source_rotation", scene="desk", source="cam", degrees=20,
                                        by=True, seconds=1, smooth="steady")
        self.assertAlmostEqual(answer["degrees"], 10.0)
        degrees = [t["rotation"] for t in self.transforms()]
        self.assertTrue(all(0 <= d < 360 for d in degrees))
        self.assertAlmostEqual(degrees[-1], 10.0)

    async def test_filter_setting(self) -> None:
        self.assertEqual(await self.actions.run("obs.animate_filter_setting", source="cam", filter="fade",
                                                setting="opacity", value=0, seconds=0), {"value": 0.0})
        self.assertEqual(self.obs.sent("SetSourceFilterSettings")[-1],
                         {"sourceName": "cam", "filterName": "fade", "filterSettings": {"opacity": 0.0}})
        await self.actions.run("obs.animate_filter_setting", source="cam", filter="fade", setting="brightness",
                               value=0.5, seconds=0)  # never changed: from the filter's default
        await self.actions.run("obs.animate_filter_setting", source="cam", filter="fade", setting="size", value=9,
                               seconds=1, smooth="steady")
        sizes = [d["filterSettings"]["size"] for d in self.obs.sent("SetSourceFilterSettings")[2:]]
        self.assertTrue(all(isinstance(s, int) for s in sizes))  # a whole-number setting stays whole
        with self.assertRaisesRegex(ValueError, "not a number"):
            await self.actions.run("obs.animate_filter_setting", source="cam", filter="fade", setting="on", value=1)
        with self.assertRaisesRegex(ValueError, "is a colour"):
            await self.actions.run("obs.animate_filter_setting", source="cam", filter="fade", setting="color_add",
                                   value=1)
        with self.assertRaisesRegex(ValueError, "no setting"):
            await self.actions.run("obs.animate_filter_setting", source="cam", filter="fade", setting="nope",
                                   value=1)

    async def test_filter_setting_list_follows_the_filter(self) -> None:
        settings = await self.actions.get("obs.animate_filter_setting").options["setting"]("fade")
        self.assertEqual(settings, ["brightness", "opacity", "size"])  # numbers only (no colours), defaults too

    async def test_volume_fade(self) -> None:
        self.assertEqual(await self.actions.run("obs.animate_volume", source="cam", volume=0.2, seconds=1),
                         {"volume": 0.2})
        sent = self.obs.sent("SetInputVolume")
        self.assertEqual(sent[0]["inputVolumeMul"], 1.0)
        self.assertEqual(sent[-1], {"inputName": "cam", "inputVolumeMul": 0.2})

    async def test_unknown_smooth(self) -> None:
        with self.assertRaisesRegex(ValueError, "use one of"):
            await self.actions.run("obs.animate_volume", source="cam", volume=0, smooth="wobbly")


if __name__ == "__main__":
    unittest.main()
