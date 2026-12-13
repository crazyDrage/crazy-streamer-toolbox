import json
import tempfile
import unittest
from pathlib import Path

import httpx

from streamer_toolbox.connections.fansly.fansly_api import FanslyApi
from streamer_toolbox.connections.fansly_connection import FanslyConnection, room_for
from streamer_toolbox.core.connections.secret_file import SecretFile
from streamer_toolbox.core.events.event_bus import EventBus
from tests.fakes.fake_session_claim import FakeSessionClaim

ROOM = "944685982488227840"
TYPED = "111111111111"
LINK = "https://fansly.com/managementsession/claim/abc"
# the shapes Fansly answered with on his account (2026-12-10 / 11), private values made up
CHATTERS = {"success": True, "response": {
    "chatters": [{"accountId": "7", "chatRoomId": ROOM, "createdAt": 1, "username": "kit"}],
    "aggregationData": {"accounts": [{"id": "7", "username": "kit", "displayName": "Kit", "email": "kit@example.com",
                                      "mainWallet": {"balance": 5}}]}}}
CHANNEL = {"success": True, "response": {"chatRoomId": ROOM, "streamKey": "sk_secret", "accountId": "1"}}


class TestFanslySession(unittest.IsolatedAsyncioTestCase):
    """His 12-10 / 11: the Management Session on the Fansly tab (claimed from its link), a Send chat message box,
    the chatroom from the session, and "we should choose between chat room or token, and not use both"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.session = SecretFile(Path(self._dir.name) / "fansly_session.txt", "Management Session")
        self.asked: list[httpx.Request] = []
        self.status = 200
        self.claimer = FakeSessionClaim()
        self.saved: list[dict] = []

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        if request.url.path.endswith("streaming/channel"):
            return httpx.Response(self.status, json=CHANNEL)
        if request.method == "POST":
            return httpx.Response(self.status, json={"success": True, "response": {}})
        return httpx.Response(self.status, json=CHATTERS)

    def _fansly(self, way: str = "session", chatroom: str = TYPED, enabled: bool = False) -> FanslyConnection:
        def save(values: dict) -> None:
            self.saved.append(values)
            fansly.configure({**fansly.settings, **values})

        fansly = FanslyConnection({"enabled": enabled, "way": way, "chatroom": chatroom}, EventBus(),
                                  "ws://127.0.0.1:1/", session=self.session, claimer=self.claimer,
                                  api=FanslyApi(self.session, httpx.MockTransport(self._answer)), save_settings=save)
        return fansly

    async def test_claim_keeps_the_token_and_the_session_s_chatroom_only(self) -> None:
        fansly = self._fansly()
        self.assertIn(ROOM, await fansly.claim_session(LINK))
        self.assertEqual((self.claimer.links, self.session.read()), ([LINK], "session-token"))
        self.assertEqual(self.saved, [{"session_chatroom": ROOM}])
        self.assertNotIn("sk_secret", json.dumps(self.saved))
        self.assertEqual(fansly.chatroom(), ROOM)  # the session's, not the typed one
        fansly.forget_session()
        self.assertFalse(fansly.has_session())
        self.assertEqual(fansly.settings["session_chatroom"], "")

    async def test_the_chatroom_way_uses_the_typed_one_and_never_the_session(self) -> None:
        self.session.write("session-token")
        fansly = self._fansly("chatroom")
        self.assertEqual(fansly.chatroom(), TYPED)
        self.assertEqual([f.key for f in fansly.fields()], ["chatroom"])
        with self.assertRaisesRegex(PermissionError, "pick it on the Fansly tab"):
            await fansly.chatters()
        with self.assertRaisesRegex(PermissionError, "pick it on the Fansly tab"):
            await self._fansly("chatroom", enabled=True).send_chat("hi")
        self.assertEqual(self.asked, [])  # the session was never used

    def test_the_session_way_shows_no_chatroom_field_and_needs_the_session_s_room(self) -> None:
        self.assertEqual(self._fansly().fields(), [])
        with self.assertRaisesRegex(ValueError, "isn't known yet"):
            room_for({"way": "session", "chatroom": TYPED})
        self.assertEqual(room_for({"way": "session", "chatroom": TYPED, "session_chatroom": ROOM}), ROOM)
        with self.assertRaisesRegex(ValueError, "No chatroom yet"):
            room_for({"way": "chatroom", "chatroom": ""})  # removed

    async def test_a_session_claimed_before_learns_its_chatroom_when_asked(self) -> None:
        self.session.write("session-token")  # claimed earlier (his test of 12-10)
        fansly = self._fansly()
        self.assertEqual(await fansly.chatters(), [{"id": "7", "username": "kit", "display_name": "Kit"}])
        self.assertEqual(self.saved, [{"session_chatroom": ROOM}])
        request = self.asked[-1]
        self.assertEqual((request.headers["authorization"], request.url.params["chatRoomIds"]),
                         ("session-token", ROOM))
        self.assertNotIn("kit@example.com", json.dumps(await fansly.chatters()))

    async def test_a_wrong_link_keeps_nothing(self) -> None:
        with self.assertRaises(ValueError):
            await self._fansly().claim_session("https://fansly.com/someone")
        self.assertFalse(self.session.read_or_empty())

    async def test_send_chat_writes_in_the_session_s_chatroom(self) -> None:
        fansly = self._fansly(enabled=True)
        with self.assertRaisesRegex(PermissionError, "claim one"):
            await fansly.send_chat("hi")
        self.session.write("session-token")
        await fansly.send_chat("hello chat")
        request = self.asked[-1]
        self.assertEqual((request.method, request.url.path, request.headers["authorization"]),
                         ("POST", "/api/v1/chatroom/message", "session-token"))
        self.assertEqual(json.loads(request.content), {"chatRoomId": ROOM, "content": "hello chat"})
        with self.assertRaisesRegex(ValueError, "empty"):
            await fansly.send_chat("  ")

    async def test_switched_off_doesn_t_write(self) -> None:
        self.session.write("session-token")
        with self.assertRaisesRegex(Exception, "switched off"):
            await self._fansly().send_chat("hi")

    async def test_a_session_fansly_doesn_t_take_says_what_to_do(self) -> None:
        self.session.write("session-token")
        self.status = 401
        with self.assertRaisesRegex(PermissionError, "Management page"):
            await self._fansly().chatters()

    async def test_connect_with_the_session_way_asks_for_its_chatroom_first(self) -> None:
        self.session.write("session-token")
        fansly = self._fansly()
        status = await fansly.test({**fansly.settings})
        self.assertNotIn("isn't known yet", status.detail)  # it got the chatroom; reaching the socket is next
        self.assertEqual(self.asked[0].url.path, "/api/v1/streaming/channel")
