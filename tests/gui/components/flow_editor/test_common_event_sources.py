import unittest

from streamer_toolbox.core.events.common_events import SAME
from streamer_toolbox.gui.components.flow_editor.common_event_sources import sources


class CommonEventSourcesTest(unittest.TestCase):
    def test_donation_and_paid_redeem(self):
        self.assertEqual(sources("donation"), [("Twitch", "Bits (cheer)"), ("YouTube", "Super Chat"),
                                               ("YouTube", "Super Sticker"), ("Rumble", "Rant"), ("Fansly", "Tip")])
        self.assertEqual(sources("paid_redeem"), [("Twitch", "Power-up or Bits combo"),
                                                  ("StreamSocket", "Extension event (bits)")])

    def test_the_platform_is_not_said_twice(self):
        self.assertIn(("YouTube", "New member"), sources("sub"))
        self.assertEqual(sources("redeem"), [("Twitch", "Redeem")])

    def test_every_common_event_has_its_connections(self):
        for kind in set(SAME.values()):
            with self.subTest(kind=kind):
                self.assertEqual(len(sources(kind)), sum(1 for same in SAME.values() if same == kind))

    def test_a_platform_event_has_none(self):
        self.assertEqual(sources("twitch.cheer"), [])


if __name__ == "__main__":
    unittest.main()
