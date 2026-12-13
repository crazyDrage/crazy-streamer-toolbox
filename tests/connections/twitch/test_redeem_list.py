import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem
from streamer_toolbox.connections.twitch.redeem_list import RedeemList
from streamer_toolbox.connections.twitch.twitch_reward import TwitchReward

HYDRATE = TwitchReward("Hydrate", cost=100, id="t1", by_toolbox=True)
LIZARD = TwitchReward("Lizard", cost=500, id="t2")


class TestRedeemList(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "connections" / "twitch" / "redeems.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_takes_in_twitchs_rewards_with_their_id_as_own_id(self) -> None:
        redeems = RedeemList(self.path)
        redeems.sync([HYDRATE, LIZARD])
        self.assertEqual([(r.id, r.title, r.on_twitch) for r in redeems.all()],
                         [("t1", "Hydrate", True), ("t2", "Lizard", True)])
        self.assertEqual([r.title for r in RedeemList(self.path).all()], ["Hydrate", "Lizard"])  # kept in the file

    def test_one_gone_from_twitch_stays_with_its_settings(self) -> None:
        redeems = RedeemList(self.path)
        redeems.sync([HYDRATE, LIZARD])
        redeems.put(replace(redeems.get("t2"), group="Halloween"))
        redeems.sync([HYDRATE])  # deleted on the dashboard
        lizard = redeems.get("t2")
        self.assertEqual((lizard.on_twitch, lizard.reward.cost, lizard.group), (False, 500, "Halloween"))

    def test_twitch_is_right_while_it_is_on_there(self) -> None:
        redeems = RedeemList()
        redeems.sync([HYDRATE])
        redeems.sync([replace(HYDRATE, title="Drink water", cost=50)])
        self.assertEqual((redeems.get("t1").title, redeems.get("t1").reward.cost), ("Drink water", 50))

    def test_own_id_and_twitchs_id_turn_into_each_other(self) -> None:
        redeems = RedeemList()
        redeems.put(LocalRedeem("local-1", replace(HYDRATE, id="t9")))  # put on Twitch again: a new id there
        self.assertEqual(redeems.stable_id("t9"), "local-1")
        self.assertEqual(redeems.twitch_id("local-1"), "t9")
        self.assertEqual(redeems.twitch_id("t9"), "t9")  # Twitch's own id stays as it is
        self.assertEqual((redeems.stable_id("x"), redeems.twitch_id("x")), ("x", "x"))  # unknown: as it is
        redeems.put(LocalRedeem("local-2", replace(LIZARD, id="")))
        self.assertEqual(redeems.twitch_id("local-2"), "")  # not on Twitch

    def test_a_reward_put_on_again_keeps_its_own_id_through_a_sync(self) -> None:
        redeems = RedeemList()
        redeems.put(LocalRedeem("t1", replace(HYDRATE, id="t5")))
        redeems.sync([replace(HYDRATE, id="t5")])
        self.assertEqual([r.id for r in redeems.all()], ["t1"])

    def test_groups(self) -> None:
        redeems = RedeemList()
        redeems.put(LocalRedeem("a", HYDRATE, "halloween"))
        redeems.put(LocalRedeem("b", LIZARD, "Game X"))
        redeems.put(LocalRedeem("c", TwitchReward("Boo"), "halloween"))
        self.assertEqual(redeems.groups(), ["Game X", "halloween"])
        self.assertEqual([r.id for r in redeems.in_group("HALLOWEEN")], ["a", "c"])

    def test_a_broken_file_is_put_aside_not_written_over(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{not json", encoding="utf-8")
        redeems = RedeemList(self.path)
        self.assertEqual(redeems.all(), [])
        aside = list(self.path.parent.glob("redeems.broken-*.json"))
        self.assertEqual(len(aside), 1)
        self.assertEqual(aside[0].read_text(encoding="utf-8"), "{not json")

    def test_reads_a_file_with_fields_it_does_not_know(self) -> None:
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"redeems": [{"id": "a", "group": "g", "reward": {
            "title": "Hydrate", "cost": 7, "id": "", "from_a_newer_toolbox": 1}}]}), encoding="utf-8")
        self.assertEqual(RedeemList(self.path).get("a"), LocalRedeem("a", TwitchReward("Hydrate", cost=7), "g"))


if __name__ == "__main__":
    unittest.main()
