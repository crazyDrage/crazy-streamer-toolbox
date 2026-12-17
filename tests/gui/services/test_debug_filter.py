import unittest

from streamer_toolbox.gui.services.debug_filter import KEY, OWN, DebugFilter
from streamer_toolbox.gui.services.message_entry import MessageEntry

HEART = MessageEntry("20:00:01", "run", "heartrate · flow.event_heart_rate_update: 1 boxes", "heartrate",
                     "flow.event_heart_rate_update")
CHAT = MessageEntry("20:00:02", "run", "twitch.chat · flow.event_chat_twitch: 9 boxes", "twitch.chat",
                    "flow.event_chat_twitch")
SAVED = MessageEntry("20:00:03", "positive", "Saved")
WAIT = MessageEntry("20:00:04", "ongoing", "OBS: trying again in 5 s")


class TestDebugFilter(unittest.TestCase):
    """What the Debug list hides (his 12-16: types, sources, "hide everything similar" for the heart rate)."""

    def setUp(self) -> None:
        self.storage: dict = {}
        self.filter = DebugFilter(self.storage)

    def test_shows_everything_at_first(self) -> None:
        self.assertTrue(all(self.filter.shows(e) for e in (HEART, CHAT, SAVED, WAIT)))

    def test_lines_like_one_hide_the_same_source_and_flow(self) -> None:
        self.filter.hide("similar", self.filter.similar_of(HEART))
        self.assertFalse(self.filter.shows(HEART))
        self.assertTrue(self.filter.shows(CHAT))
        self.assertEqual(self.filter.similar(), ["heartrate · flow.event_heart_rate_update"])

    def test_a_message_is_like_another_apart_from_its_numbers(self) -> None:
        self.filter.hide("similar", self.filter.similar_of(WAIT))
        self.assertFalse(self.filter.shows(MessageEntry("20:01:00", "ongoing", "OBS: trying again in 20 s")))
        self.assertTrue(self.filter.shows(MessageEntry("20:01:00", "ongoing", "OBS: connected")))

    def test_types_and_sources(self) -> None:
        self.filter.hide("kinds", "info")  # the messages, "ongoing" with them
        self.assertFalse(self.filter.shows(WAIT))
        self.assertTrue(self.filter.shows(SAVED))
        self.filter.hide("sources", OWN)
        self.assertFalse(self.filter.shows(SAVED))
        self.assertTrue(self.filter.shows(HEART))

    def test_kept_in_the_storage_and_shown_again(self) -> None:
        self.filter.hide("sources", "heartrate")
        self.assertEqual(self.storage[KEY], {"sources": ["heartrate"]})
        self.assertFalse(DebugFilter(self.storage).shows(HEART))  # after a restart
        version = self.filter.version
        self.filter.show("sources", "heartrate")
        self.assertTrue(self.filter.shows(HEART))
        self.assertGreater(self.filter.version, version)
        self.filter.hide("kinds", "run")
        self.filter.show_all()
        self.assertTrue(self.filter.shows(CHAT))

    def test_a_broken_storage_value_hides_nothing(self) -> None:
        self.storage[KEY] = {"kinds": "run", "sources": None}
        self.assertTrue(self.filter.shows(CHAT))
        with self.assertRaises(ValueError):
            self.filter.hide("colours", "red")


if __name__ == "__main__":
    unittest.main()
