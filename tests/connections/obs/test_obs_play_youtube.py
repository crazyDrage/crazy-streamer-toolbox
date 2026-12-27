import asyncio
import unittest
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI
from fastapi.testclient import TestClient

from streamer_toolbox.api.youtube_router import build_youtube_router
from streamer_toolbox.connections.obs.obs_media_playback import ObsMediaPlayback
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.youtube.youtube_plays import YoutubePlays
from tests.fakes.fake_obs_script import FakeObsScript

LINK = "https://youtu.be/jNQXAC9IVRw?t=5"


class TestObsPlayYoutube(unittest.IsolatedAsyncioTestCase):
    """His 12-23: "a box which is taking a youtube link and plays in OBS ... No downloading"."""

    def setUp(self) -> None:
        self.obs = FakeObsScript({"CreateInput": {"sceneItemId": 21}, "GetSceneItemList": {"sceneItems": []}})
        self.plays = YoutubePlays()
        self.actions = ActionRegistry()
        ObsMediaPlayback(ObsRequests(self.obs.call), youtube=self.plays, port=8850,
                         youtube_timeout=1).add_to(self.actions)

    def page(self) -> tuple[str, dict]:
        """What the new Browser source shows, and the query of its address."""
        settings = self.obs.sent("CreateInput")[0]["inputSettings"]
        return settings["url"], {k: v[0] for k, v in parse_qs(urlsplit(settings["url"]).query).items()}

    async def the_page_says(self, *steps: tuple[str, float]) -> None:
        while not self.obs.sent("CreateInput"):
            await asyncio.sleep(0.005)
        play = self.page()[1]["play"]
        for state, seconds in steps:
            await asyncio.sleep(0.01)
            self.plays.report(play, state, seconds)

    async def test_plays_the_link_in_a_browser_source_and_removes_it_after(self) -> None:
        page = asyncio.create_task(self.the_page_says(("playing", 19.0), ("ended", 19.0)))
        result = await self.actions.run("obs.play_youtube", scene="desktop", link=LINK)
        await page
        url, query = self.page()
        self.assertTrue(url.startswith("http://127.0.0.1:8850/youtube/player?"))
        self.assertEqual(("jNQXAC9IVRw", "5"), (query["v"], query["start"]))
        created = self.obs.sent("CreateInput")[0]
        self.assertEqual(("browser_source", True), (created["inputKind"], created["inputSettings"]["reroute_audio"]))
        self.assertTrue(created["inputName"].startswith("youtube_"))
        self.assertEqual({"seconds": 19.0, "source": created["inputName"]}, result)
        self.assertEqual([{"inputName": created["inputName"]}], self.obs.sent("RemoveInput"))

    async def test_without_waiting_it_goes_on_and_still_removes_it(self) -> None:
        page = asyncio.create_task(self.the_page_says(("playing", 19.0)))
        result = await self.actions.run("obs.play_youtube", scene="desktop", link=LINK, wait=False,
                                        start_at="10", stop_after="0.05")
        await page
        self.assertEqual(("10", 0.05), (self.page()[1]["start"], result["seconds"]))
        self.assertEqual([], self.obs.sent("RemoveInput"))
        await asyncio.sleep(0.15)
        self.assertEqual(1, len(self.obs.sent("RemoveInput")))

    async def test_a_video_that_cant_be_played_outside_youtube_says_so_and_goes(self) -> None:
        async def refused() -> None:
            while not self.obs.sent("CreateInput"):
                await asyncio.sleep(0.005)
            self.plays.report(self.page()[1]["play"], "error", error="150")

        page = asyncio.create_task(refused())
        with self.assertRaisesRegex(RuntimeError, "can't be played outside YouTube"):
            await self.actions.run("obs.play_youtube", scene="desktop", link=LINK)
        await page
        self.assertEqual(1, len(self.obs.sent("RemoveInput")))

    async def test_not_a_youtube_link(self) -> None:
        with self.assertRaisesRegex(ValueError, "not a YouTube video link"):
            await self.actions.run("obs.play_youtube", scene="desktop", link="https://www.twitch.tv/x")
        self.assertEqual([], self.obs.sent("CreateInput"))


class TestYoutubeRouter(unittest.TestCase):
    def test_the_page_sends_its_address_and_reports_count_only_for_an_open_play(self) -> None:
        plays = YoutubePlays()
        app = FastAPI()
        app.include_router(build_youtube_router(plays))
        client = TestClient(app)
        page = client.get("/youtube/player?v=jNQXAC9IVRw&play=x")
        self.assertEqual(200, page.status_code)
        self.assertEqual("strict-origin-when-cross-origin", page.headers["referrer-policy"])
        self.assertIn("iframe_api", page.text)
        play = plays.open()
        self.assertEqual({"known": True}, client.post("/youtube/state", json={"play": play, "state": "playing",
                                                                              "seconds": 19}).json())
        self.assertEqual({"known": False}, client.post("/youtube/state", json={"play": "guess",
                                                                               "state": "ended"}).json())


if __name__ == "__main__":
    unittest.main()
