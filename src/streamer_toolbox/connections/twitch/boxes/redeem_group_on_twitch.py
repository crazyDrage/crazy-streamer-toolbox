from typing import TYPE_CHECKING

from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.connections.twitch_connection import TwitchConnection


class RedeemGroupOnTwitch(Box):
    name = "set_redeem_group_on_twitch"
    label = "Redeem group on Twitch"
    help = "Puts every redeem of a group (Twitch tool → Redeems) on Twitch, or takes them off (waiting redeems " \
           "get their points back). Doesn't ask first. All or none: fails when they don't all fit in Twitch's 50"
    group = "Channel points"
    hints = {"on_twitch": "off: deleted on Twitch, waiting redeems get their points back"}

    def __init__(self, twitch: "TwitchConnection") -> None:
        self._twitch = twitch
        self.options = {"redeem_group": self.group_names}

    async def group_names(self) -> list[str]:
        return self._twitch.redeems.groups()

    async def run(self, redeem_group: str, on_twitch: bool = True) -> None:
        ids = [r.id for r in self._twitch.redeems.all() if r.group.casefold() == redeem_group.strip().casefold()]
        if not ids:
            raise KeyError(f"no redeem is in the group {redeem_group!r}")
        if on_twitch:
            await self._twitch.redeems.put_on(ids)
        else:
            await self._twitch.redeems.take_off(ids)
