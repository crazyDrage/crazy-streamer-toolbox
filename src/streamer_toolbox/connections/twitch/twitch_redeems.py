from dataclasses import replace

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem
from streamer_toolbox.connections.twitch.redeem_list import RedeemList
from streamer_toolbox.connections.twitch.twitch_full import TwitchFull
from streamer_toolbox.core.interfaces.local_redeems import LocalRedeems
from streamer_toolbox.core.interfaces.reward_manager import RewardManager

LIMIT = 50  # Twitch: at most 50 custom rewards per channel, switched off ones included


class TwitchRedeems(LocalRedeems):
    """The local redeem list against Twitch (his 12-11: "deactivate = deleted from Twitch, activate = created on
    Twitch", to have more than 50). Every change reads Twitch first, so a reward deleted or made on the
    dashboard meanwhile counts."""

    limit = LIMIT

    def __init__(self, rewards: RewardManager, redeems: RedeemList) -> None:
        self._rewards = rewards
        self._list = redeems

    def all(self) -> list[LocalRedeem]:
        return self._list.all()

    def groups(self) -> list[str]:
        return self._list.groups()

    async def refresh(self) -> list[LocalRedeem]:
        self._list.sync(await self._rewards.list_rewards())
        return self._list.all()

    async def used(self) -> int:
        return sum(r.on_twitch for r in await self.refresh())

    async def put_on(self, redeem_ids: list[str]) -> None:
        await self.refresh()
        wanted = [r for r in self._known(redeem_ids) if not r.on_twitch]
        if not wanted:
            return
        used = sum(r.on_twitch for r in self._list.all())
        if used + len(wanted) > LIMIT:
            raise TwitchFull(len(wanted), used, LIMIT)
        taken = {r.title.casefold() for r in self._list.all() if r.on_twitch}
        clash = [r.title for r in wanted if r.title.casefold() in taken]
        if clash:
            raise ValueError(f"Twitch already has a reward called {', '.join(clash)} (titles must differ)")
        for redeem in wanted:
            made = await self._rewards.save_reward(replace(redeem.reward, id=""))
            self._list.put(replace(redeem, reward=made))

    async def take_off(self, redeem_ids: list[str]) -> None:
        await self.refresh()
        going = [r for r in self._known(redeem_ids) if r.on_twitch]
        theirs = [r.title for r in going if not r.reward.by_toolbox]
        if theirs:
            raise PermissionError(f"{', '.join(theirs)}: made on Twitch's dashboard, so only the dashboard can "
                                  "delete it (Twitch's rule)")
        for redeem in going:
            await self._rewards.delete_reward(redeem.reward.id)
            self._list.put(replace(redeem, reward=replace(redeem.reward, id="")))

    async def waiting(self, redeem_ids: list[str]) -> int:
        counted = [r for r in self._known(redeem_ids)
                   if r.on_twitch and r.reward.by_toolbox and not r.reward.skip_queue]
        return sum([await self._rewards.waiting_redeems(r.reward.id) for r in counted])

    async def save(self, redeem: LocalRedeem, on_twitch: bool) -> LocalRedeem:
        before = self._list.get(redeem.id)
        if redeem.on_twitch and (before is None or before.reward != redeem.reward):
            redeem = replace(redeem, reward=await self._rewards.save_reward(redeem.reward))
        self._list.put(redeem)
        if on_twitch and not redeem.on_twitch:
            await self.put_on([redeem.id])
        return self._list.get(redeem.id) or redeem

    async def forget(self, redeem_id: str) -> None:
        await self.take_off([redeem_id])
        self._list.remove(redeem_id)

    def _known(self, redeem_ids: list[str]) -> list[LocalRedeem]:
        found = [self._list.get(i) for i in redeem_ids]
        missing = [i for i, r in zip(redeem_ids, found) if r is None]
        if missing:
            raise KeyError(f"not in the redeem list: {', '.join(missing)}")
        return [r for r in found if r is not None]
