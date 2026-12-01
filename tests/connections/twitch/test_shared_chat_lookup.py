import unittest

from streamer_toolbox.connections.twitch.shared_chat_lookup import NOT_SHARED, SharedChatLookup
from tests.fakes.fake_helix import FakeHelix


class TestSharedChatLookup(unittest.IsolatedAsyncioTestCase):
    """His 12-01: "can we see if the shared chat is enabled?" Twitch's session gives ids; the names are asked."""

    async def test_not_in_a_shared_chat(self) -> None:
        helix = FakeHelix({("GET", "shared_chat/session"): {"data": []}})
        self.assertEqual(NOT_SHARED, await SharedChatLookup(helix).now("42"))
        self.assertEqual([("GET", "shared_chat/session", {"broadcaster_id": "42"}, {})], helix.calls)

    async def test_in_one_with_the_other_channels_and_the_host(self) -> None:
        helix = FakeHelix({
            ("GET", "shared_chat/session"): {"data": [{
                "session_id": "s1", "host_broadcaster_id": "77",
                "participants": [{"broadcaster_id": "77"}, {"broadcaster_id": "42"}, {"broadcaster_id": "88"}]}]},
            ("GET", "users"): {"data": [{"id": "77", "login": "guest", "display_name": "Guest"},
                                        {"id": "88", "login": "third", "display_name": "Third"}]}})
        self.assertEqual({"active": True, "channels": ["Guest", "Third"], "channel_logins": ["guest", "third"],
                          "host": "Guest", "host_login": "guest", "session_id": "s1"},
                         await SharedChatLookup(helix).now("42"))


if __name__ == "__main__":
    unittest.main()
