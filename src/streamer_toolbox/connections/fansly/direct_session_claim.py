import re
from typing import Any

import httpx

from streamer_toolbox.connections.fansly.fansly_api import API, HEADERS
from streamer_toolbox.connections.fansly.fansly_client_check import FanslyClientCheck
from streamer_toolbox.connections.fansly.session_claim import CLAIM_LINK, SessionClaim
from streamer_toolbox.core.web.web_client import web_client

SITE = "https://fansly.com"
CLAIM_PATH = "/api/v1/management/managementsession/claim"


class DirectSessionClaim(SessionClaim):
    """Claims a Management Session with plain web requests, no window (his 12-11: "check no window"; "as backup,
    if it doesn't work, we open the window"). What Fansly's page does when he presses Continue, recorded
    2026-12-11 (temp/research/14_fansly.md): GET device/id, then POST management/managementsession/claim with
    {"token": <the code at the end of the link>} and the page's check headers (FanslyClientCheck, its key read
    from Fansly's main.js each time). Anything unexpected raises, so the backup can take over. Neither the link
    nor the token is logged."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    async def claim(self, link: str) -> str:
        code = _code_in(link)
        async with web_client(self._transport, timeout=30, follow_redirects=True) as client:
            key = FanslyClientCheck.key_from(await _main_js(client))
            device = await client.get(f"{API}/device/id", params={"ngsw-bypass": "true"}, headers=HEADERS)
            device_id = str(_response(device, "the device id"))
            answer = await client.post(f"{API}/management/managementsession/claim",
                                       params={"ngsw-bypass": "true"}, json={"token": code},
                                       headers={**HEADERS, **FanslyClientCheck.headers(key, CLAIM_PATH, device_id)})
        token = _token_in(_response(answer, "the claim"))
        if not token:
            raise RuntimeError("Fansly's claim answer has no token where the toolbox looks for it")
        return token


def _code_in(link: str) -> str:
    link = str(link).strip()
    if not link.startswith(CLAIM_LINK):
        raise ValueError(f"That isn't a claim link: it starts with {CLAIM_LINK}")
    code = link[len(CLAIM_LINK):].split("?", 1)[0].strip("/")
    if not code:
        raise ValueError("The claim link has no code at its end")
    return code


async def _main_js(client: httpx.AsyncClient) -> str:
    page = await client.get(SITE, headers={"user-agent": HEADERS["user-agent"]})
    found = re.search(r'\ssrc\s*=\s*"(main\.[^"]*?\.js)"', page.text, re.IGNORECASE)
    if found is None:
        raise RuntimeError("Fansly's page has no main.js where it used to be")
    return (await client.get(f"{SITE}/{found.group(1)}", headers={"user-agent": HEADERS["user-agent"]})).text


def _response(answer: httpx.Response, what: str) -> Any:
    try:
        body = answer.json()
    except ValueError:
        body = {}
    if answer.status_code != 200 or not body.get("success"):
        raise RuntimeError(f"Fansly refused {what} (HTTP {answer.status_code})")
    return body.get("response")


def _token_in(found: Any) -> str:
    """The session's token in the claim's answer: its `token`, also one level down (e.g. under `session`)."""
    if isinstance(found, dict):
        if isinstance(found.get("token"), str):
            return found["token"]
        for value in found.values():
            if isinstance(value, dict) and isinstance(value.get("token"), str):
                return value["token"]
    return ""
