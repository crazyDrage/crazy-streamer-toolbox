from typing import Any

from streamer_toolbox.core.interfaces.point_bank import PointBank
from streamer_toolbox.core.points.point_store import PointStore

WHY = "flow"  # the history's reason: the Points boxes are the only ones that change points through a bank


class LocalPointBank(PointBank):
    """The points in the toolbox's own store (config/points/points.json)."""

    def __init__(self, store: PointStore) -> None:
        self._store = store

    async def get(self, viewer: str, platform: str = "twitch", user_id: str = "") -> int:
        return self._store.get(viewer, platform, user_id)

    async def add(self, viewer: str, amount: int, platform: str = "twitch", user_id: str = "") -> int:
        return self._store.add(viewer, amount, platform, user_id, WHY)

    async def set(self, viewer: str, points: int, platform: str = "twitch", user_id: str = "") -> int:
        return self._store.set(viewer, points, platform, user_id, WHY)

    async def spend(self, viewer: str, amount: int, platform: str = "twitch", user_id: str = "") -> bool:
        return self._store.spend(viewer, amount, platform, user_id, WHY)

    async def top(self, count: int = 10) -> list[dict[str, Any]]:
        return self._store.top(count)
