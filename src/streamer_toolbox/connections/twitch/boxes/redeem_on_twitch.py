from typing import TYPE_CHECKING

from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.connections.twitch_connection import TwitchConnection


class RedeemOnTwitch(Box):
    name = "set_redeem_on_twitch"
    label = "Redeem on Twitch"
    help = "Puts a redeem of the toolbox's list on Twitch, or takes it off (off = deleted on Twitch: redeems " \
           "still waiting get their points back; it stays in the list and its flows stay connected). Doesn't " \
           "ask first. Fails when Twitch has 50 already"
    group = "Channel points"
    hints = {"on_twitch": "off: deleted on Twitch, waiting redeems get their points back"}

    def __init__(self, twitch: "TwitchConnection") -> None:
        self._twitch = twitch
        self.options = {"reward": self._twitch.reward_choices}

    async def run(self, reward: str, on_twitch: bool = True) -> None:
        if on_twitch:
            await self._twitch.redeems.put_on([reward])
        else:
            await self._twitch.redeems.take_off([reward])
