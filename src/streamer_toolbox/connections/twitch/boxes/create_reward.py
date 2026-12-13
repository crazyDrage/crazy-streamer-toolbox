from typing import TYPE_CHECKING, Any

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem
from streamer_toolbox.connections.twitch.redeem_list import RedeemList
from streamer_toolbox.connections.twitch.twitch_reward import TwitchReward
from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.connections.twitch_connection import TwitchConnection


class CreateReward(Box):
    """His 12-12: the settings of the Redeems page (Tools → Twitch), and it goes into the toolbox's redeem list
    like one made there."""

    name = "create_reward"
    label = "Create reward"
    help = "Makes a new channel point reward in the toolbox's redeem list (Tools → Twitch → Redeems), with the " \
           "settings of the Redeems page, and puts it on Twitch. Gives its id. Fails when a redeem with that " \
           "title is in the list already, or when Twitch has 50 (then it is in the list, off Twitch)"
    group = "Channel points"
    labels = {"prompt": "Description", "needs_text": "Viewers type a text", "cooldown": "Cooldown (s)",
              "max_per_stream": "Max per stream", "max_per_user": "Max per viewer",
              "skip_queue": "Skip the request queue", "enabled": "Viewers see it", "on_twitch": "Put it on Twitch now"}
    hints = {"title": "what viewers see", "cost": "points", "prompt": "shown with it",
             "needs_text": "it arrives as input in the flow", "cooldown": "0 = none",
             "max_per_stream": "0 = no limit", "max_per_user": "0 = no limit",
             "skip_queue": "marked done at once: then it can't be refunded any more",
             "group": "redeems switched on and off together (e.g. Halloween); empty = none",
             "on_twitch": "off: only in the toolbox's list, put it on Twitch later (Redeem on Twitch)"}

    colors = ("color",)

    def __init__(self, twitch: "TwitchConnection") -> None:
        self._twitch = twitch

    async def run(self, title: str, cost: int = 100, prompt: str = "", color: str = "#9147FF",
                  needs_text: bool = False, cooldown: int = 0, max_per_stream: int = 0, max_per_user: int = 0,
                  skip_queue: bool = False, enabled: bool = True, paused: bool = False, group: str = "",
                  on_twitch: bool = True) -> str:
        title = str(title or "").strip()
        if not title:
            raise ValueError("a reward needs a title")
        redeems = self._twitch.redeems
        if to_bool(on_twitch):
            await redeems.refresh()
        if any(r.title.casefold() == title.casefold() for r in redeems.all()):
            raise ValueError(f"the redeem list has {title!r} already (titles must differ)")
        reward = TwitchReward(title, max(int(_number(cost) or 1), 1), str(prompt or ""), str(color or "#9147FF"),
                              to_bool(enabled), to_bool(paused), to_bool(needs_text), to_bool(skip_queue),
                              int(_number(cooldown)), int(_number(max_per_stream)), int(_number(max_per_user)))
        made = await redeems.save(LocalRedeem(RedeemList.new_id(), reward, str(group or "").strip()),
                                  to_bool(on_twitch))
        return made.id


def _number(value: Any) -> float:
    """A number field's value; 0 for empty."""
    return float(value) if str(value or "").strip() else 0
