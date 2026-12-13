import unittest
from pathlib import Path

from streamer_toolbox.connections.fansly import browser_session_claim
from streamer_toolbox.connections.fansly.browser_session_claim import BrowserSessionClaim


class TestBrowserSessionClaim(unittest.IsolatedAsyncioTestCase):
    """The parts without a real browser; the whole claim was tried on his account (2026-12-10)."""

    async def test_refuses_what_isn_t_a_claim_link_before_opening_anything(self) -> None:
        opened = []
        claim = BrowserSessionClaim(browsers=[Path(__file__)], launch=opened.append)
        with self.assertRaisesRegex(ValueError, "claim link"):
            await claim.claim("https://fansly.com/creator/management")
        self.assertEqual(opened, [])

    async def test_says_so_when_there_is_no_browser(self) -> None:
        claim = BrowserSessionClaim(browsers=[Path("no/such/browser.exe")], launch=lambda command: None)
        with self.assertRaisesRegex(RuntimeError, "Chromium browser"):
            await claim.claim("https://fansly.com/managementsession/claim/abc")

    def test_waits_past_the_null_the_page_stores_while_it_claims(self) -> None:
        token_in = browser_session_claim._token_in
        self.assertEqual([token_in(None), token_in("null"), token_in("{}"), token_in("not json")], ["", "", "", ""])
        self.assertEqual(token_in('{"token": "abc", "id": "1"}'), "abc")
