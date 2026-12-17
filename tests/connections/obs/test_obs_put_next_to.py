import unittest

from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from tests.fakes.fake_obs_script import FakeObsScript


class TestObsPutNextTo(unittest.IsolatedAsyncioTestCase):
    """His 12-15: a source placed like a template goes over it (the default) or under it. OBS counts from the
    bottom and places the item after taking it out of the list."""

    async def _move(self, template_at: int, item_at: int, under: bool) -> int:
        obs = FakeObsScript({"GetSceneItemIndex": [{"sceneItemIndex": template_at}, {"sceneItemIndex": item_at}]})
        await ObsRequests(obs.call).put_next_to("s", 21, 5, under)
        self.assertEqual(obs.sent("GetSceneItemIndex"), [{"sceneName": "s", "sceneItemId": 5},
                                                         {"sceneName": "s", "sceneItemId": 21}])
        return obs.sent("SetSceneItemIndex")[0]["sceneItemIndex"]

    async def test_a_new_item_on_top_goes_right_over_or_right_under(self) -> None:
        self.assertEqual(await self._move(2, 9, under=False), 3)
        self.assertEqual(await self._move(2, 9, under=True), 2)  # the template moves up to 3

    async def test_an_item_below_the_template_goes_right_over_or_right_under(self) -> None:
        self.assertEqual(await self._move(5, 1, under=False), 5)  # out of the list: the template is 4 then
        self.assertEqual(await self._move(5, 1, under=True), 4)

    async def test_under_a_template_at_the_bottom(self) -> None:
        self.assertEqual(await self._move(0, 9, under=True), 0)


if __name__ == "__main__":
    unittest.main()
