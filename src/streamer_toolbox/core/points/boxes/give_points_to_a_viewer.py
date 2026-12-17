from typing import Any

from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.points.boxes.point_box import PointBox, PLATFORMS, ID_HINT, _viewer, _whole


class GivePointsToAViewer(PointBox):
    name = "give"
    label = "Pass points to another viewer"
    help = "One viewer gives points to another (fails if they don't have that many)"
    group = "Points"
    options = {"platform": fixed_choices(PLATFORMS)}
    hints = {"giver_id": ID_HINT, "receiver_id": "the receiver's user_id, when the flow has it (empty = by name)"}

    async def run(self, giver: str, receiver: str, amount: int = 1, platform: str = "twitch", giver_id: str = "",
                  receiver_id: str = "") -> dict[str, Any]:
        amount = _whole(amount)
        if amount <= 0:
            raise ValueError("the amount to give must be above 0")
        bank = self._bank()
        giver_id, receiver_id = str(giver_id or ""), str(receiver_id or "")
        if not await bank.spend(_viewer(giver), amount, platform, giver_id):
            raise ValueError(f"{giver} doesn't have {amount} points")
        return {"giver": await bank.get(_viewer(giver), platform, giver_id),
                "receiver": await bank.add(_viewer(receiver), amount, platform, receiver_id)}
