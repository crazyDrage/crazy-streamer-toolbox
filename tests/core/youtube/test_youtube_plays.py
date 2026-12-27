import asyncio
import unittest

from streamer_toolbox.core.youtube.youtube_plays import YoutubePlays


class TestYoutubePlays(unittest.IsolatedAsyncioTestCase):
    async def test_playing_then_ended(self) -> None:
        plays = YoutubePlays()
        play = plays.open()
        asyncio.get_running_loop().call_later(0.01, plays.report, play, "playing", 19.0)
        self.assertEqual(19.0, await plays.started(play, 1))
        asyncio.get_running_loop().call_later(0.01, plays.report, play, "ended", 19.0)
        self.assertEqual(19.0, await plays.ended(play))

    async def test_an_error_in_words(self) -> None:
        plays = YoutubePlays()
        play = plays.open()
        plays.report(play, "error", error="150")
        with self.assertRaisesRegex(RuntimeError, "can't be played outside YouTube"):
            await plays.started(play, 1)

    async def test_stop_after_and_no_start(self) -> None:
        plays = YoutubePlays()
        play = plays.open()
        with self.assertRaisesRegex(TimeoutError, "didn't start"):
            await plays.started(play, 0.01)
        self.assertEqual(0.02, await plays.ended(play, 0.02))

    def test_only_an_open_play_takes_reports(self) -> None:
        plays = YoutubePlays()
        self.assertFalse(plays.report("guessed", "ended"))
        play = plays.open()
        self.assertTrue(plays.report(play, "playing"))
        plays.close(play)
        self.assertFalse(plays.report(play, "ended"))
        self.assertEqual(24, len(play))  # random, not guessable


if __name__ == "__main__":
    unittest.main()
