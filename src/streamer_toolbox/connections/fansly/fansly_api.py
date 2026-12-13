from typing import Any

import httpx

from streamer_toolbox.core.connections.secret_file import SecretFile
from streamer_toolbox.core.web.web_client import web_client

API = "https://apiv3.fansly.com/api/v1"
# what Fansly's website sends along (ZerGo0/fansly.streamerbot sendMessage.cs)
HEADERS = {"accept": "application/json, text/plain, */*", "origin": "https://fansly.com",
           "referer": "https://fansly.com/", "fansly-client-id": "891628335845621760",
           "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/146.0.0.0 Safari/537.36"}


class FanslyApi:
    """The few calls of Fansly's website API that need his Management Session (no official API; his 12-10 test):
    who is in the chatroom, and writing in it (his 12-11). The chatters' answer also carries whole account records (email, wallets, ...): only id,
    username and display name are kept, nothing else is passed on or logged."""

    def __init__(self, session: SecretFile, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._session = session
        self._transport = transport

    async def chatters(self, chatroom: str) -> list[dict[str, str]]:
        """Everyone in the chatroom now (the first 100): {id, username, display_name}."""
        found = await self._get("chatroom/chatters", {"chatRoomIds": chatroom, "limit": 100, "offset": 0,
                                                      "search": "", "ngsw-bypass": "true"})
        names = {str(a.get("id")): str(a.get("displayName") or "")
                 for a in (found.get("aggregationData") or {}).get("accounts") or [] if isinstance(a, dict)}
        return [{"id": str(c.get("accountId") or ""), "username": str(c.get("username") or ""),
                 "display_name": names.get(str(c.get("accountId"))) or str(c.get("username") or "")}
                for c in found.get("chatters") or [] if isinstance(c, dict)]

    async def my_chatroom(self) -> str:
        """The chatroom of the session's own account (his 12-11: "can't we get the chatrom from the session?").
        The answer also holds his stream key and stream addresses: only the chatroom's number is taken."""
        found = await self._get("streaming/channel", {"ngsw-bypass": "true"})
        return str(found.get("chatRoomId") or "")

    async def send_chat(self, chatroom: str, message: str) -> None:
        """Writes one message in the chatroom as the Management Session (the website's own call)."""
        await self._call("POST", "chatroom/message", {"ngsw-bypass": "true"},
                         {"chatRoomId": chatroom, "content": str(message)})

    async def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        return await self._call("GET", path, params)

    async def _call(self, method: str, path: str, params: dict[str, Any],
                    body: dict[str, Any] | None = None) -> dict[str, Any]:
        headers = {**HEADERS, "authorization": self._session.read()}
        async with web_client(self._transport, timeout=15) as client:
            response = await client.request(method, f"{API}/{path}", params=params, headers=headers, json=body)
        if response.status_code in (401, 403):
            raise PermissionError("Fansly didn't accept the Management Session: is it added on Fansly's Management "
                                  "page? Else claim a new one on the Fansly tab")
        response.raise_for_status()
        body = response.json()
        if not body.get("success"):
            raise RuntimeError(f"Fansly said no: {body.get('error') or 'no reason given'}")
        return body.get("response") or {}
