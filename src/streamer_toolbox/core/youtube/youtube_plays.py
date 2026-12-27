import asyncio
import secrets

from streamer_toolbox.core.youtube.youtube_play import YoutubePlay

# YouTube's player error codes (IFrame Player API, onError) in words
ERRORS = {"2": "the link has no valid video in it",
          "5": "the player can't play this video",
          "100": "the video isn't there (deleted or private)",
          "101": "this video can't be played outside YouTube (its owner turned that off, or it is gone or private)",
          "150": "this video can't be played outside YouTube (its owner turned that off, or it is gone or private)",
          "153": "YouTube refused the player (no page address sent)"}


class YoutubePlays:
    """The videos playing on the toolbox's YouTube page (/youtube/player), by a random id each: the page reports
    ready / playing / ended / error (POST /youtube/state) and the box that started it waits for that. A report
    for an id that isn't playing is ignored, so only the page that was opened for it can end it."""

    def __init__(self) -> None:
        self._plays: dict[str, YoutubePlay] = {}

    def open(self) -> str:
        play_id = secrets.token_hex(12)
        self._plays[play_id] = YoutubePlay()
        return play_id

    def close(self, play_id: str) -> None:
        self._plays.pop(play_id, None)

    def report(self, play_id: str, state: str, seconds: float = 0, error: str = "") -> bool:
        play = self._plays.get(str(play_id))
        if play is None:
            return False
        if seconds and seconds > 0:
            play.seconds = float(seconds)
        if state == "playing":
            play.started.set()
        elif state == "ended":
            play.started.set()
            play.ended.set()
        elif state == "error":
            code = str(error)
            play.error = ERRORS.get(code, f"YouTube's player said error {code}" if code.isdigit() else code)
            play.started.set()
            play.ended.set()
        return True

    async def started(self, play_id: str, timeout: float) -> float:
        """Waits until it plays; how long the video is (0 if not known). TimeoutError / RuntimeError when it
        doesn't."""
        play = self._plays[play_id]
        try:
            await asyncio.wait_for(play.started.wait(), timeout)
        except TimeoutError:
            raise TimeoutError(f"the YouTube video didn't start within {timeout:g} s: is the scene shown in OBS "
                               "and the internet there?") from None
        if play.error:
            raise RuntimeError(play.error)
        return play.seconds

    async def ended(self, play_id: str, limit: float = 0) -> float:
        """Waits until it's over (at most `limit` seconds when given); how long it was."""
        play = self._plays[play_id]
        try:
            await asyncio.wait_for(play.ended.wait(), limit if limit > 0 else None)
        except TimeoutError:
            return limit
        if play.error:
            raise RuntimeError(play.error)
        return play.seconds
