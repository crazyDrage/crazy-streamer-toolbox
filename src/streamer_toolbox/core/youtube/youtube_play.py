import asyncio
from dataclasses import dataclass, field


@dataclass
class YoutubePlay:
    """One video playing on the toolbox's YouTube page: what the page told so far."""

    started: asyncio.Event = field(default_factory=asyncio.Event)  # it plays (or it failed: see error)
    ended: asyncio.Event = field(default_factory=asyncio.Event)  # it's over (or it failed)
    seconds: float = 0.0  # how long the video is, once the player knows (0 for a live stream)
    error: str = ""  # what went wrong, in words
