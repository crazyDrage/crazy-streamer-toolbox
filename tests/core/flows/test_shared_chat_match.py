import unittest

from streamer_toolbox.core.flows.flow_trigger import FlowTrigger


class TestSharedChatMatch(unittest.TestCase):
    """His 12-01: a collab's shared chat comes through, but a trigger only hears it when it says so."""

    OWN = {"message": "!cat", "command": "!cat", "shared": False, "channel": "CrazyDrage"}
    SHARED = {"message": "!cat", "command": "!cat", "shared": True, "channel": "Guest"}

    def test_a_trigger_without_shared_hears_the_own_chat_only(self) -> None:
        trigger = FlowTrigger("twitch.chat", {"command": "!cat"})
        self.assertTrue(trigger.matches("twitch.chat", self.OWN))
        self.assertFalse(trigger.matches("twitch.chat", self.SHARED))
        self.assertTrue(trigger.matches("twitch.chat", {"command": "!cat"}))  # an event without the field

    def test_both_or_only_shared(self) -> None:
        both = FlowTrigger("twitch.chat", {"command": "!cat", "shared": "*"})
        only = FlowTrigger("twitch.chat", {"shared": "true"})
        self.assertTrue(both.matches("twitch.chat", self.OWN))
        self.assertTrue(both.matches("twitch.chat", self.SHARED))
        self.assertFalse(only.matches("twitch.chat", self.OWN))
        self.assertTrue(only.matches("twitch.chat", self.SHARED))
        self.assertTrue(FlowTrigger("chat", {"shared": "*", "channel": "guest"}).matches("chat", self.SHARED))


if __name__ == "__main__":
    unittest.main()
