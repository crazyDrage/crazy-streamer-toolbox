import re
from urllib.parse import parse_qs, urlsplit

VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com",
         "www.youtube-nocookie.com")
PATHS = ("shorts", "embed", "live", "v")  # youtube.com/<one of these>/<id>
TIME = re.compile(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?")


class YoutubeLink:
    """A YouTube link as the video's id and where to start (his 12-23: "a box which is taking a youtube link and
    plays in OBS"): youtube.com/watch?v=<id>&t=1m30s, youtu.be/<id>?t=90, /shorts/<id>, /embed/<id>, /live/<id>,
    or the 11 letters of the id alone."""

    @staticmethod
    def parse(text: str) -> tuple[str, int]:
        """(video id, start in seconds); ValueError for anything that isn't a YouTube video."""
        text = str(text or "").strip()
        if VIDEO_ID.fullmatch(text):
            return text, 0
        parts = urlsplit(text if "://" in text else "https://" + text)
        host = (parts.hostname or "").casefold()
        query = parse_qs(parts.query)
        path = [p for p in parts.path.split("/") if p]
        found = ""
        if host in ("youtu.be", "www.youtu.be") and path:
            found = path[0]
        elif host in HOSTS:
            if query.get("v"):
                found = query["v"][0]
            elif len(path) >= 2 and path[0] in PATHS:
                found = path[1]
        if not VIDEO_ID.fullmatch(found):
            raise ValueError(f"not a YouTube video link: {text!r} (e.g. https://www.youtube.com/watch?v=... or "
                             "https://youtu.be/...)")
        return found, _seconds((query.get("t") or query.get("start") or [""])[0])


def _seconds(text: str) -> int:
    """t=90, t=90s, t=1m30s, t=1h2m3s → seconds; anything else 0."""
    found = TIME.fullmatch(text.strip().casefold()) if text else None
    if not found:
        return 0
    hours, minutes, seconds = (int(part or 0) for part in found.groups())
    return hours * 3600 + minutes * 60 + seconds
