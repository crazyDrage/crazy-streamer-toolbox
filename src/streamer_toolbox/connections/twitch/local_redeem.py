from dataclasses import dataclass

from streamer_toolbox.connections.twitch.twitch_reward import TwitchReward


@dataclass(frozen=True)
class LocalRedeem:
    """One redeem in the toolbox's own list (his 12-11: more than Twitch's 50, at most 50 on Twitch at a time).

    id is the toolbox's own and never changes: flows keep it. A redeem taken off Twitch and put on again gets a
    new id from Twitch (reward.id); the list knows which one belongs to which. For a reward that was on Twitch
    before the list knew it, both are the same. reward.id is "" while it isn't on Twitch.
    group: his sets ("Halloween", "Game X"), switched on and off together; "" = no group."""

    id: str
    reward: TwitchReward
    group: str = ""

    @property
    def title(self) -> str:
        return self.reward.title

    @property
    def on_twitch(self) -> bool:
        return bool(self.reward.id)
