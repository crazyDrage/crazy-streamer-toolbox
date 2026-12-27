import unittest

from streamer_toolbox.connections.twitch.recent_chatters import KEEP, RecentChatters


class TestRecentChatters(unittest.TestCase):
    """His 12-23: Twitch's chatter list is minutes late; who wrote lately is known at once."""

    def setUp(self) -> None:
        self.now = 1000.0
        self.recent = RecentChatters(lambda: self.now)

    def test_who_wrote_within_the_time_newest_last(self) -> None:
        self.recent.heard({"user": "Kit", "user_login": "kit"})
        self.now += 300
        self.recent.heard({"user": "Vex", "user_login": "vex"})
        self.now += 100
        self.assertEqual(self.recent.since(600), [("kit", "Kit"), ("vex", "Vex")])
        self.assertEqual(self.recent.since(200), [("vex", "Vex")])
        self.recent.heard({"user": "Kit", "user_login": "kit"})  # wrote again: once, now the newest
        self.assertEqual(self.recent.since(600), [("vex", "Vex"), ("kit", "Kit")])
        self.assertEqual(self.recent.since(0), [])

    def test_shared_chat_and_nameless_messages_dont_count_and_old_ones_are_forgotten(self) -> None:
        self.recent.heard({"user": "Other", "user_login": "other", "shared": True})
        self.recent.heard({"user": "", "user_login": ""})
        self.assertEqual(self.recent.since(60), [])
        self.recent.heard({"user": "Kit", "user_login": "kit"})
        self.now += KEEP + 1
        self.recent.heard({"user": "Vex", "user_login": "vex"})
        self.assertEqual(self.recent.since(KEEP * 2), [("vex", "Vex")])


if __name__ == "__main__":
    unittest.main()
