import unittest

from streamer_toolbox.connections.oauth.oauth_token import OAuthToken
from streamer_toolbox.connections.twitch.boxes.shared_chat import SharedChat
from tests.fakes.fake_helix import FakeHelix


class TestSharedChatBox(unittest.IsolatedAsyncioTestCase):
    """The box Shared chat asks for the account it runs as, and says which one (account, like the events)."""

    async def test_it_asks_for_its_account_and_names_it(self) -> None:
        helix = FakeHelix({("GET", "shared_chat/session"): {"data": []}})
        token = OAuthToken.from_answer({"access_token": "a"}, user_id="42", login="CrazyDrage")
        found = await SharedChat(helix, lambda: token).run()
        self.assertEqual((False, "crazydrage"), (found["active"], found["account"]))
        self.assertEqual({"broadcaster_id": "42"}, helix.calls[0][2])


if __name__ == "__main__":
    unittest.main()
