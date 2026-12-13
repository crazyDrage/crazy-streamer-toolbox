import json
import unittest

import httpx

from streamer_toolbox.connections.fansly.backup_session_claim import BackupSessionClaim
from streamer_toolbox.connections.fansly.direct_session_claim import DirectSessionClaim
from streamer_toolbox.connections.fansly.fansly_client_check import FanslyClientCheck
from tests.connections.fansly.test_fansly_client_check import SEEN
from tests.fakes.fake_session_claim import FakeSessionClaim

LINK = "https://fansly.com/managementsession/claim/Abc123Code"


class TestDirectSessionClaim(unittest.IsolatedAsyncioTestCase):
    """His 12-11: "check no window", "as backup, if it doesn't work, we open the window"."""

    def setUp(self) -> None:
        self.asked: list[httpx.Request] = []
        self.claim_answer = {"success": True, "response": {"token": "session-token", "id": "1"}}

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        if request.url.host == "fansly.com" and request.url.path == "/":
            return httpx.Response(200, text='<script src="main.abc123.js" type="module"></script>')
        if request.url.path == "/main.abc123.js":
            return httpx.Response(200, text=SEEN)
        if request.url.path.endswith("/device/id"):
            return httpx.Response(200, json={"success": True, "response": "777"})
        return httpx.Response(200, json=self.claim_answer)

    def _claim(self) -> DirectSessionClaim:
        return DirectSessionClaim(httpx.MockTransport(self._answer))

    async def test_claims_with_the_page_s_check(self) -> None:
        self.assertEqual(await self._claim().claim(LINK), "session-token")
        claim = self.asked[-1]
        self.assertEqual((claim.method, claim.url.path), ("POST", "/api/v1/management/managementsession/claim"))
        self.assertEqual(json.loads(claim.content), {"token": "Abc123Code"})
        expected = format(FanslyClientCheck.cyrb53(
            "necvac-govry3-tybkYz_/api/v1/management/managementsession/claim_777"), "x")
        self.assertEqual((claim.headers["fansly-client-check"], claim.headers["fansly-client-id"]), (expected, "777"))

    async def test_a_token_one_level_down_is_found_too(self) -> None:
        self.claim_answer = {"success": True, "response": {"session": {"token": "deeper"}}}
        self.assertEqual(await self._claim().claim(LINK), "deeper")

    async def test_refusals_and_odd_answers_raise(self) -> None:
        self.claim_answer = {"success": False, "error": {"code": 403}}
        with self.assertRaisesRegex(RuntimeError, "refused the claim"):
            await self._claim().claim(LINK)
        self.claim_answer = {"success": True, "response": {"id": "1"}}
        with self.assertRaisesRegex(RuntimeError, "no token"):
            await self._claim().claim(LINK)

    async def test_the_window_is_the_backup(self) -> None:
        self.claim_answer = {"success": False}
        window = FakeSessionClaim("from-window")
        backup = BackupSessionClaim(self._claim(), window)
        self.assertEqual(await backup.claim(LINK), "from-window")
        self.assertEqual((backup.last_way, window.links), ("backup", [LINK]))
        self.claim_answer = {"success": True, "response": {"token": "session-token"}}
        self.assertEqual(await backup.claim(LINK), "session-token")
        self.assertEqual((backup.last_way, len(window.links)), ("direct", 1))  # no window this time

    async def test_a_wrong_link_opens_no_window(self) -> None:
        window = FakeSessionClaim()
        with self.assertRaises(ValueError):
            await BackupSessionClaim(self._claim(), window).claim("https://fansly.com/someone")
        self.assertEqual((window.links, self.asked), ([], []))
