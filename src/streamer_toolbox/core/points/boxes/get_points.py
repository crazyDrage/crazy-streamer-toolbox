from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.points.boxes.point_box import PointBox, PLATFORMS, ID_HINT, _viewer


class GetPoints(PointBox):
    name = "get"
    label = "Get points"
    help = "How many points a viewer has"
    live = True
    group = "Points"
    options = {"platform": fixed_choices(PLATFORMS)}
    hints = {"viewer": "usually Start's user_login", "platform": "empty = twitch", "user_id": ID_HINT}

    async def run(self, viewer: str, platform: str = "twitch", user_id: str = "") -> int:
        return await self._bank().get(_viewer(viewer), platform, str(user_id or ""))
