import unittest
from dataclasses import replace

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem
from streamer_toolbox.connections.twitch.redeem_list import RedeemList
from streamer_toolbox.connections.twitch.twitch_full import TwitchFull
from streamer_toolbox.connections.twitch.twitch_redeems import LIMIT, TwitchRedeems
from streamer_toolbox.connections.twitch.twitch_reward import TwitchReward
from tests.fakes.fake_reward_manager import FakeRewardManager


class TestTwitchRedeems(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.twitch = FakeRewardManager([TwitchReward("Hydrate", cost=100, id="r1", by_toolbox=True),
                                         TwitchReward("Dashboard one", id="r2")])
        self.list = RedeemList()
        self.redeems = TwitchRedeems(self.twitch, self.list)

    async def test_off_deletes_on_twitch_and_on_makes_it_again_with_the_same_own_id(self) -> None:
        await self.redeems.refresh()
        await self.redeems.take_off(["r1"])
        self.assertEqual([r.title for r in self.twitch.rewards], ["Dashboard one"])
        hydrate = self.list.get("r1")
        self.assertEqual((hydrate.on_twitch, hydrate.reward.cost), (False, 100))
        await self.redeems.put_on(["r1"])
        made = next(r for r in self.twitch.rewards if r.title == "Hydrate")
        self.assertNotEqual(made.id, "r1")  # Twitch gives a new id
        self.assertEqual((self.list.twitch_id("r1"), self.list.stable_id(made.id)), (made.id, "r1"))

    async def test_a_dashboard_reward_cant_be_taken_off_and_nothing_else_goes_either(self) -> None:
        await self.redeems.refresh()
        with self.assertRaises(PermissionError) as caught:
            await self.redeems.take_off(["r1", "r2"])
        self.assertIn("Dashboard one", str(caught.exception))
        self.assertEqual(len(self.twitch.rewards), 2)

    async def test_full_twitch_makes_none_of_them(self) -> None:
        self.twitch.rewards += [TwitchReward(f"Filler {n}", id=f"f{n}") for n in range(LIMIT - 3)]  # 49 on
        self.list.put(LocalRedeem("a", TwitchReward("A")))
        self.list.put(LocalRedeem("b", TwitchReward("B")))
        with self.assertRaises(TwitchFull) as caught:
            await self.redeems.put_on(["a", "b"])
        self.assertEqual((caught.exception.wanted, caught.exception.used), (2, 49))
        self.assertIn("take 1 off Twitch first", str(caught.exception))
        self.assertEqual(len(self.twitch.rewards), 49)
        await self.redeems.put_on(["a"])  # one still fits
        self.assertEqual(await self.redeems.used(), 50)

    async def test_a_title_twitch_already_has_is_refused_before_asking_twitch(self) -> None:
        self.list.put(LocalRedeem("x", TwitchReward("hydrate")))
        with self.assertRaises(ValueError):
            await self.redeems.put_on(["x"])

    async def test_save_changes_twitch_only_for_one_that_is_there(self) -> None:
        await self.redeems.refresh()
        hydrate = self.list.get("r1")
        await self.redeems.save(replace(hydrate, reward=replace(hydrate.reward, cost=5)), on_twitch=False)
        self.assertEqual(next(r.cost for r in self.twitch.rewards if r.id == "r1"), 5)
        dashboard = self.list.get("r2")
        await self.redeems.save(replace(dashboard, group="Old"), on_twitch=False)  # only the group: Twitch not asked
        self.assertEqual(self.list.get("r2").group, "Old")
        made = await self.redeems.save(LocalRedeem("local-1", TwitchReward("Boo", cost=3)), on_twitch=True)
        self.assertTrue(made.on_twitch)
        kept = await self.redeems.save(LocalRedeem("local-2", TwitchReward("Later")), on_twitch=False)
        self.assertFalse(kept.on_twitch)
        self.assertEqual(len(self.twitch.rewards), 3)

    async def test_forget_takes_it_off_twitch_and_out_of_the_list(self) -> None:
        await self.redeems.refresh()
        await self.redeems.forget("r1")
        self.assertIsNone(self.list.get("r1"))
        self.assertEqual([r.id for r in self.twitch.rewards], ["r2"])

    async def test_waiting_counts_only_queues_twitch_can_tell(self) -> None:
        """His 12-11: ask before taking off only when redeems wait in the queue."""
        self.twitch.rewards.append(TwitchReward("Fast", id="r3", by_toolbox=True, skip_queue=True))
        self.twitch.waiting = {"r1": 3, "r2": 4, "r3": 5}
        await self.redeems.refresh()
        self.list.put(LocalRedeem("off", TwitchReward("Off Twitch")))
        self.assertEqual(await self.redeems.waiting(["r1"]), 3)
        self.assertEqual(await self.redeems.waiting(["r2", "r3", "off"]), 0)  # dashboard, skips the queue, off
        self.twitch.waiting = {}
        self.assertEqual(await self.redeems.waiting(["r1"]), 0)

    async def test_an_unknown_id_is_named(self) -> None:
        with self.assertRaises(KeyError):
            await self.redeems.put_on(["nope"])


if __name__ == "__main__":
    unittest.main()
