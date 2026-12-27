import unittest
from unittest.mock import patch

from streamer_toolbox.connections.obs.boxes.obs_media_playback_shared import fitted_like, with_file_size
from streamer_toolbox.connections.obs.obs_request_error import ObsRequestError
from streamer_toolbox.core.media.mp4_header_probe import Mp4HeaderProbe
from streamer_toolbox.core.media.video_size import VideoSize

# his 12-23 video soundboard template: a stopped Media Source (OBS: width 0) with a 640x360 video, at 0.314
STOPPED = {"positionX": 658.5, "positionY": 0.0, "width": 0.0, "height": 0.0, "scaleX": 0.3140625,
           "scaleY": 0.3138889, "boundsType": "OBS_BOUNDS_NONE", "boundsWidth": 0.0, "boundsHeight": 0.0,
           "alignment": 5, "cropLeft": 0, "cropRight": 0, "cropTop": 0, "cropBottom": 0}


class TestPlaceLikeFileSize(unittest.IsolatedAsyncioTestCase):
    """His 12-23: "`sound board - RIP`: too small, `sound board - dog`: hight too big". Every video now fits
    into the box the template's own video is shown in (201 x 113), whatever its own size."""

    def setUp(self) -> None:
        self.asked = []

    async def requests(self, request: str, data: dict) -> dict:
        self.asked.append((request, data))
        if data["inputName"] == "a scene":
            raise ObsRequestError(request, 600, "not an input")
        return {"inputSettings": {"local_file": "C:/videos/template.mp4"}}

    async def test_a_stopped_video_gives_the_size_of_its_file(self) -> None:
        with patch.object(Mp4HeaderProbe, "probe", return_value=VideoSize(640, 360)):
            sized = await with_file_size(self.requests, "toolbox_video_soundboard", STOPPED)
        place = fitted_like(sized)
        self.assertEqual("OBS_BOUNDS_SCALE_INNER", place["boundsType"])
        self.assertAlmostEqual(place["boundsWidth"], 201.0, places=0)
        self.assertAlmostEqual(place["boundsHeight"], 113.0, places=0)
        self.assertNotIn("scaleX", place)  # the box decides the size, not the template's scale

    async def test_a_template_with_a_size_or_bounds_is_not_asked(self) -> None:
        for now in ({**STOPPED, "width": 300.0, "height": 200.0},
                    {**STOPPED, "boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsWidth": 300.0}):
            self.assertIs(await with_file_size(self.requests, "x", now), now)
        self.assertEqual([], self.asked)

    async def test_no_file_or_no_input_keeps_the_scale_as_before(self) -> None:
        self.assertIs(await with_file_size(self.requests, "a scene", STOPPED), STOPPED)
        with patch.object(Mp4HeaderProbe, "probe", return_value=None):
            self.assertIs(await with_file_size(self.requests, "not a video", STOPPED), STOPPED)
        self.assertEqual(0.3140625, fitted_like(STOPPED)["scaleX"])


if __name__ == "__main__":
    unittest.main()
