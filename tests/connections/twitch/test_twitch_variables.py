import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from streamer_toolbox.connections.twitch.twitch_variables import GROUP, TwitchVariables
from streamer_toolbox.core.variables.variable_store import VariableStore


def at(text: str) -> float:
    return datetime.fromisoformat(text).timestamp()


class TestTwitchVariables(unittest.TestCase):
    """His 12-11: the widget values as variables in twitch_variables, made at the first connect, corrected with
    Twitch's values, kept up to date from the events."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = VariableStore(Path(self.tmp.name) / "variables")
        self.now = at("2026-12-11T20:00:00")
        self.variables = TwitchVariables(self.store, clock=lambda: self.now)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_made_with_twitchs_values_group_and_names_in_texts(self) -> None:
        kept = self.variables.make({"followers_total": 120, "latest_follower": "Kit", "subs_total": 7,
                                    "sub_points": 9})
        self.assertEqual(kept, [])
        self.assertEqual((self.store.get("twitch_followers_total"), self.store.get("twitch_latest_follower"),
                          self.store.get("twitch_sub_points")), (120, "Kit", 9))
        self.assertEqual(self.store.groups.of("twitch_sub_points"), GROUP)
        self.assertEqual(self.store.text_names.variable("Sub points"), "twitch_sub_points")
        self.assertEqual(self.store.get("twitch_follows"), [])

    def test_ones_there_already_keep_their_value_and_are_named(self) -> None:
        self.store.set("twitch_latest_raider", "Vex")
        self.store.set("mine", 1)
        self.store.text_names.put("mine", "Latest follower")  # his own variable has the name: it stays his
        self.assertEqual(self.variables.existing(), ["twitch_latest_raider"])
        self.assertEqual(self.variables.make({}), ["twitch_latest_raider"])
        self.assertEqual(self.store.get("twitch_latest_raider"), "Vex")
        self.assertEqual(self.store.text_names.variable("Latest follower"), "mine")

    def test_events_count_this_stream_and_this_month(self) -> None:
        self.variables.make({"followers_total": 10})
        self.variables.heard("twitch.follow", {"user": "Kit"})
        self.now = at("2026-12-11T21:00:00")
        self.variables.heard("twitch.online", {})
        self.now = at("2026-12-11T21:05:00")
        self.variables.heard("twitch.follow", {"user": "Vex"})
        self.variables.heard("twitch.cheer", {"user": "Kit", "bits": 100})
        self.variables.heard("twitch.cheer", {"user": "Vex", "bits": 30})
        self.variables.heard("twitch.cheer", {"user": "Kit", "bits": 5})
        self.variables.heard("twitch.resub", {"user": "Kit", "months": 4})
        self.variables.heard("twitch.raid", {"user": "Lizard", "viewers": 12})
        get = self.store.get
        self.assertEqual((get("twitch_latest_follower"), get("twitch_followers_total")), ("Vex", 12))
        self.assertEqual((get("twitch_followers_stream"), get("twitch_followers_month")), (1, 2))
        self.assertEqual((get("twitch_bits_stream"), get("twitch_latest_cheer_bits")), (135, 5))
        self.assertEqual((get("twitch_top_cheerer_stream"), get("twitch_top_cheerer_stream_bits")), ("Kit", 105))
        self.assertEqual((get("twitch_latest_subscriber"), get("twitch_latest_sub_months")), ("Kit", 4))
        self.assertEqual((get("twitch_latest_raider"), get("twitch_raids_stream")), ("Lizard", 1))

    def test_a_new_month_starts_at_0_and_old_entries_go(self) -> None:
        self.variables.make({})
        self.now = at("2026-11-30T20:00:00")
        self.variables.heard("twitch.online", {})
        self.variables.heard("twitch.follow", {"user": "Kit"})
        self.now = at("2026-12-02T20:00:00")
        self.variables.heard("twitch.online", {})
        self.variables.heard("twitch.follow", {"user": "Vex"})
        self.assertEqual(self.store.get("twitch_followers_month"), 1)
        self.assertEqual([e["user"] for e in self.store.get("twitch_follows")], ["Vex"])

    def test_twitch_corrects_and_its_bits_win_over_the_count(self) -> None:
        self.variables.make({})
        self.variables.heard("twitch.cheer", {"user": "Kit", "bits": 100})
        self.assertEqual(self.store.get("twitch_bits_month"), 100)
        self.variables.correct({"bits_month": 250, "followers_total": 3})
        self.assertEqual((self.store.get("twitch_bits_month"), self.store.get("twitch_followers_total")), (250, 3))
        self.variables.correct({})  # Twitch said nothing about bits: its value stays
        self.variables.heard("twitch.cheer", {"user": "Vex", "bits": 5})
        self.assertEqual(self.store.get("twitch_bits_month"), 255)
        self.now = at("2027-01-01T10:00:00")  # a new month starts at 0
        self.variables.heard("twitch.cheer", {"user": "Vex", "bits": 7})
        self.assertEqual(self.store.get("twitch_bits_month"), 7)


if __name__ == "__main__":
    unittest.main()
