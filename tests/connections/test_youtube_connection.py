import asyncio
import json
import socket
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx

from streamer_toolbox.connections.oauth.oauth_token import OAuthToken
from streamer_toolbox.connections.oauth.account_tokens import AccountTokens
from streamer_toolbox.connections.youtube.youtube_events import youtube_events
from streamer_toolbox.connections.youtube_connection import YouTubeConnection
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.connections.current_account import ACCOUNT
from streamer_toolbox.core.connections.not_connected_error import NotConnectedError
from streamer_toolbox.core.events.event_bus import EventBus
from streamer_toolbox.core.events.event_fields import EVENT_FIELDS
from tests.fakes.fake_youtube import READ, WRITE, FakeYouTube

BROADCAST = {"id": "vid1", "snippet": {"title": "Lizards", "liveChatId": "chat1"}}
KIT = {"channelId": "UC2", "displayName": "Kit", "isChatOwner": False, "isChatModerator": True,
       "isChatSponsor": True}


def message(kind: str, author: dict | None = None, message_id: str = "m1", **details) -> dict:
    """A liveChatMessage the way YouTube's reference describes it."""
    return {"kind": "youtube#liveChatMessage", "id": message_id, "snippet": {"type": kind, **details},
            "authorDetails": author or {"channelId": "UC3", "displayName": "Ann"}}


TEXT = message("textMessageEvent", KIT, textMessageDetails={"messageText": "!lizard two times"})
SUPERCHAT = message("superChatEvent", message_id="m2", superChatDetails={
    "amountMicros": "5000000", "currency": "eur", "amountDisplayString": "€5.00", "userComment": "for snacks",
    "tier": 2})


async def until(check, timeout: float = 3.0) -> None:
    end = time.monotonic() + timeout
    while not check():
        if time.monotonic() > end:
            raise AssertionError("timed out")
        await asyncio.sleep(0.02)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TestYouTubeConnection(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name) / "youtube"
        self.main = {"name": ""}
        self.store = AccountTokens(folder, lambda file: folder / file, lambda: self.main["name"],
                                   lambda name: self.main.update(name=name))
        self.youtube = FakeYouTube()
        self.events = EventBus()
        self.seen: list[tuple[str, dict]] = []

        async def record(kind, data):
            self.seen.append((kind, data))

        self.events.subscribe(record)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def connection(self, **settings) -> YouTubeConnection:
        connection = YouTubeConnection({"enabled": True, "client_id": "cid", "client_secret": "secret", **settings},
                                       self.store, self.events, self.youtube.transport, login_timeout=5, look=0.05)
        connection._every = lambda: 0.02  # the test doesn't wait YouTube's seconds
        return connection

    def save_token(self, scopes: tuple[str, ...] = (READ,), expires_in: float = 3600) -> None:
        self.store.save(OAuthToken("access-1", "refresh-1", time.time() + expires_in, scopes, "UC1", "crazyDrage"))

    def test_a_chat_message_and_what_else_comes_through_the_chat(self) -> None:
        self.assertEqual(youtube_events(TEXT), [("youtube.chat", {
            "user": "Kit", "message": "!lizard two times", "command": "!lizard", "args": "two times", "role": "mod",
            "user_id": "UC2", "message_id": "m1", "platform": "youtube"})])
        money = {"user": "Ann", "amount": 5, "currency": "EUR", "message": "for snacks", "platform": "youtube"}
        self.assertEqual(youtube_events(SUPERCHAT), [("youtube.superchat", money), ("tip", money)])
        sticker = youtube_events(message("superStickerEvent", superStickerDetails={
            "superStickerMetadata": {"stickerId": "s", "altText": "a lizard waving"}, "amountMicros": 1990000,
            "currency": "USD"}))
        self.assertEqual([(kind, data["amount"], data["message"]) for kind, data in sticker],
                         [("youtube.supersticker", 1.99, "a lizard waving"), ("tip", 1.99, "a lizard waving")])
        events = [*youtube_events(TEXT), *youtube_events(SUPERCHAT), *sticker, *youtube_events(message(
            "newSponsorEvent", newSponsorDetails={"memberLevelName": "Lizard", "isUpgrade": False})),
            *youtube_events(message("memberMilestoneChatEvent", memberMilestoneChatDetails={
                "userComment": "a year!", "memberMonth": 12, "memberLevelName": "Lizard"})),
            *youtube_events(message("membershipGiftingEvent", membershipGiftingDetails={
                "giftMembershipsCount": 5, "giftMembershipsLevelName": "Lizard"}))]
        self.assertEqual(events[-3:], [
            ("youtube.member", {"user": "Ann", "level": "Lizard", "upgrade": False, "platform": "youtube"}),
            ("youtube.member_milestone", {"user": "Ann", "months": 12, "level": "Lizard", "message": "a year!",
                                          "platform": "youtube"}),
            ("youtube.gift_members", {"user": "Ann", "amount": 5, "level": "Lizard", "platform": "youtube"})])
        for kind, data in events:
            # what the Start box offers is what comes; role: the event bus adds it (RoleBook)
            self.assertEqual(set(data) - {"role"}, set(EVENT_FIELDS[kind]) - {"role", "account"})  # the connection adds it
        for kind in ("tombstone", "userBannedEvent", "giftMembershipReceivedEvent", "chatEndedEvent"):
            self.assertEqual(youtube_events(message(kind)), [])
        self.assertEqual(youtube_events({"snippet": "broken"}), [])

    def test_step_by_step_reads_googles_client_file_and_the_tab_has_no_client_fields(self) -> None:
        connection = YouTubeConnection({"redirect_url": "http://localhost:17564"}, self.store, self.events)
        self.assertFalse(connection.settings_file())  # his 12-11: no file upload on the tab
        data = json.dumps({"installed": {"client_id": "cid", "client_secret": "sec"}}).encode()
        self.assertEqual({"client_id": "cid", "client_secret": "sec"}, connection.client_from_file(data))
        self.assertEqual(["may_write"], [f.key for f in connection.fields()])

    def test_request_speeds_are_saved_and_never_too_fast(self) -> None:
        saved: list[dict] = []
        connection = YouTubeConnection({}, self.store, self.events, save_settings=saved.append)
        self.assertEqual((10.0, 60.0), connection.request_seconds())
        connection.set_request_seconds(1, -5)
        self.assertEqual([{"seconds": "3", "follower_check": "0"}], saved)

    async def test_the_guide_saves_the_client_and_add_account_needs_one(self) -> None:
        saved: list[dict] = []
        connection = YouTubeConnection({}, self.store, self.events, save_settings=saved.append,
                                       open_browser=lambda url: self.fail("no client: no browser"))
        self.assertFalse(connection.has_client())
        with self.assertRaisesRegex(ValueError, "Step by step"):
            await connection.add_account(False, lambda link: None)
        connection.set_client({"client_id": " cid ", "client_secret": "sec", "enabled": True})
        self.assertEqual([{"client_id": "cid", "client_secret": "sec"}], saved)  # only the client's own keys

        alone = YouTubeConnection({}, self.store, self.events)  # no saver: into the connection itself
        alone.set_client({"client_id": "cid", "client_secret": "sec"})
        self.assertTrue(alone.has_client())

    async def test_it_is_off_until_switched_on_and_start_never_opens_a_browser(self) -> None:
        self.assertFalse(YouTubeConnection({}, self.store, self.events).settings["enabled"])
        connection = self.connection()
        await connection.start()
        self.assertEqual(connection.status.state, ConnectionState.ERROR)
        self.assertIn("press Connect", connection.status.detail)
        self.assertEqual(self.youtube.calls, [])

    async def test_waits_for_a_stream_then_passes_the_chat_on_until_it_ends(self) -> None:
        self.save_token()
        connection = self.connection()
        await connection.start()
        await until(lambda: ("Chat", "waiting for a stream") in connection.status.facts)
        self.assertEqual(self.seen, [])
        old = message("textMessageEvent", message_id="m0", textMessageDetails={"messageText": "before"})
        self.youtube.pages = [
            {"items": [old], "nextPageToken": "p1", "pollingIntervalMillis": 10},  # the history: not news
            {"items": [TEXT, SUPERCHAT], "nextPageToken": "p2", "pollingIntervalMillis": 10},
            {"items": [], "nextPageToken": "p3", "pollingIntervalMillis": 10},
            httpx.Response(403, json={"error": {"message": "The live chat is no longer live.",
                                                "errors": [{"reason": "liveChatEnded"}]}})]
        self.youtube.broadcast = BROADCAST
        await until(lambda: any(kind == "youtube.offline" for kind, _ in self.seen))
        self.youtube.broadcast = None
        await self.events.wait_idle()
        self.assertEqual([kind for kind, _ in self.seen][:5], [
            "youtube.online", "youtube.chat", "youtube.superchat", "tip", "youtube.offline"])
        self.assertEqual(self.seen[0][1], {"title": "Lizards", "platform": "youtube", "account": "crazydrage",
                                           "main_account": "crazydrage"})
        asked = [params.get("pageToken", "") for method, name, params in self.youtube.calls
                 if (method, name) == ("GET", "liveChat/messages")]
        self.assertEqual(asked[:4], ["", "p1", "p2", "p3"])  # each ask continues where the last ended
        await connection.stop()
        self.assertEqual(connection.status.state, ConnectionState.OFF)

    async def test_new_subscribers_come_from_the_subscriber_check(self) -> None:
        """His failsafe of 2026-11-05 "for every platform": YouTube has no event for a subscriber at all."""
        def asked() -> int:
            return sum(name == "subscriptions" for _, name, _ in self.youtube.calls)

        self.save_token()
        self.youtube.subscribers = [("UCa", "Ann")]
        with patch("streamer_toolbox.core.followers.follower_check.FASTEST", 0.01):
            connection = self.connection(follower_check="0.01")
            await connection.start()
            await until(lambda: asked() >= 1)  # the first ask: Ann was there before, not news
            self.youtube.subscribers = [("UCb", "Bee"), ("UCa", "Ann")]
            await until(lambda: asked() >= 4)
            await connection.stop()
        follows = [data for kind, data in self.seen if kind == "youtube.follow"]
        self.assertEqual(follows, [{"user": "Bee", "user_id": "UCb", "followed_at": "2026-11-06T10:00:00Z",
                                    "platform": "youtube", "account": "crazydrage",
                                    "main_account": "crazydrage"}])
        self.assertEqual(set(follows[0]) - {"main_account"}, set(EVENT_FIELDS["youtube.follow"]))

    async def test_several_accounts_a_second_channel_listens_and_a_bot_writes_in_the_main_chat(self) -> None:
        """His "multi account option should be possible for every streaming platform" (2026-11-06)."""
        self.save_token()
        self.store.save_account(OAuthToken("access-1", "r2", time.time() + 3600, (READ,), "UC5", "second"))
        self.store.save_account(OAuthToken("access-1", "r3", time.time() + 3600, (READ, WRITE), "UC9", "drage_bot"))
        self.youtube.broadcast = BROADCAST
        connection = self.connection(listen=["second", "drage_bot"], bot_accounts=["drage_bot"])
        self.assertEqual(connection.account_names(), ["crazydrage", "drage_bot", "second"])
        await connection.start()
        self.assertEqual(connection.listening_accounts(), ["crazydrage", "second"])  # a bot never listens
        await until(lambda: {d.get("account") for k, d in self.seen if k == "youtube.online"}
                    == {"crazydrage", "second"})
        mark = ACCOUNT.set("drage_bot")
        try:
            await connection.send_chat("hi from the bot")
        finally:
            ACCOUNT.reset(mark)
        self.assertEqual(self.youtube.sent[0]["snippet"]["liveChatId"], "chat1")  # the main account's chat
        with self.assertRaises(PermissionError):  # the main account may only read
            await connection.send_chat("hi")
        await connection.remove_account("second")
        self.assertEqual((connection.account_names(), connection.settings["listen"]),
                         (["crazydrage", "drage_bot"], ["drage_bot"]))
        await connection.stop()

    async def test_an_expired_login_is_renewed_and_keeps_who_it_is(self) -> None:
        self.save_token(expires_in=10)
        connection = self.connection()
        await connection.start()
        self.assertEqual(connection.status.state, ConnectionState.CONNECTED, connection.status.detail)
        saved = self.store.load()
        self.assertEqual((saved.access_token, saved.refresh_token, saved.login, saved.scopes),
                         ("access-2", "refresh-1", "crazyDrage", (READ,)))  # an old login keeps its name
        await connection.stop()
        self.save_token(expires_in=10)
        self.youtube.refresh_ok = False
        await connection.start()
        self.assertEqual(connection.status.state, ConnectionState.ERROR)
        self.assertIn("press Connect", connection.status.detail)

    async def test_a_used_up_quota_is_told_and_waited_out(self) -> None:
        self.save_token()
        self.youtube.broadcast = BROADCAST
        self.youtube.pages = [httpx.Response(403, json={"error": {"message": "quota", "errors": [
            {"reason": "quotaExceeded"}]}})]
        connection = self.connection()
        await connection.start()
        await until(lambda: connection.status.state is ConnectionState.ERROR)
        self.assertIn("quota is used up", connection.status.detail)
        asked = len(self.youtube.calls)
        await asyncio.sleep(0.2)
        self.assertEqual(len(self.youtube.calls), asked)  # no asking in a loop
        await connection.stop()

    async def test_a_channel_without_live_streaming_is_told_plainly_and_isnt_a_login_problem(self) -> None:
        self.save_token()
        self.youtube.not_enabled = True
        connection = self.connection()
        await connection.start()
        await until(lambda: connection.status.state is ConnectionState.ERROR)
        self.assertIn("live streaming isn't switched on", connection.status.detail)
        self.assertNotIn("press Connect", connection.status.detail)
        asked = len(self.youtube.calls)
        await asyncio.sleep(0.2)
        self.assertEqual(len(self.youtube.calls), asked)  # no asking in a loop
        await connection.stop()

    async def test_connect_logs_in_through_the_browser_and_asks_only_to_read(self) -> None:
        port = free_port()
        opened = []

        def browser(url: str) -> None:  # stands in for the streamer allowing the app
            opened.append(url)
            state = parse_qs(urlsplit(url).query)["state"][0]
            asyncio.get_running_loop().create_task(visit(f"http://localhost:{port}/?code=the-code&state={state}"))

        async def visit(url: str) -> None:
            async with httpx.AsyncClient() as client:
                await client.get(url)

        connection = YouTubeConnection({}, self.store, self.events, self.youtube.transport, open_browser=browser,
                                       login_timeout=5)
        settings = {"client_id": "cid", "client_secret": "secret", "redirect_url": f"http://localhost:{port}"}
        self.assertEqual((await connection.test({})).state, ConnectionState.ERROR)
        status = await connection.test(settings)
        self.assertEqual((status.state, status.facts), (ConnectionState.CONNECTED, (("Channel", "crazydrage"),)),
                         status.detail)  # the account's name: its handle, else its title as letters and _
        self.assertEqual(self.store.names(), ["crazydrage"])
        query = parse_qs(urlsplit(opened[0]).query)
        self.assertEqual((query["scope"], query["access_type"]), ([READ], ["offline"]))
        saved = self.store.load()
        self.assertEqual((saved.access_token, saved.refresh_token, saved.user_id), ("access-2", "refresh-2", "UC1"))
        # "May write in chat" switched on: the read-only login isn't enough, Connect asks for the bigger permission
        self.youtube.scope = f"{READ} {WRITE}"
        status = await connection.test({**settings, "may_write": "yes"})
        self.assertEqual(status.state, ConnectionState.CONNECTED, status.detail)
        self.assertEqual(parse_qs(urlsplit(opened[1]).query)["scope"], [f"{READ} {WRITE}"])
        self.assertEqual(self.store.load().scopes, (READ, WRITE))

    async def test_send_chat_needs_his_switch_and_a_live_stream(self) -> None:
        self.save_token()
        self.youtube.broadcast = BROADCAST
        connection = self.connection()
        await connection.start()
        await until(lambda: ("Chat", "listening") in connection.status.facts)
        with self.assertRaises(PermissionError):  # a read-only login
            await connection.send_chat("hi")
        await connection.stop()
        with self.assertRaises(NotConnectedError):
            await connection.send_chat("hi")
        self.save_token((READ, WRITE))
        self.youtube.broadcast = None
        connection = self.connection(may_write="yes")
        await connection.start()
        await until(lambda: ("Chat", "waiting for a stream") in connection.status.facts)
        with self.assertRaises(NotConnectedError):  # not live: no chat to write in
            await connection.send_chat("hi")
        self.youtube.broadcast = BROADCAST
        await until(lambda: ("Chat", "listening") in connection.status.facts)
        actions = ActionRegistry()
        connection.add_actions(actions)
        await actions.run("youtube.send_chat", message="hello chat")
        self.assertEqual(self.youtube.sent, [{"snippet": {
            "liveChatId": "chat1", "type": "textMessageEvent", "textMessageDetails": {"messageText": "hello chat"}}}])
        self.assertIn(("May write", "yes"), connection.status.facts)
        await connection.stop()


if __name__ == "__main__":
    unittest.main()
