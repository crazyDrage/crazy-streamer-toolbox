import logging
from collections.abc import Callable

import json

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse

from streamer_toolbox.core.interfaces.message_inbox import MessageInbox

log = logging.getLogger(__name__)
REFUSED = 1008  # the websocket's "policy violation": a wrong key, an unknown connection, switched off


def build_inbound_router(find_inbox: Callable[[str], MessageInbox | None]) -> APIRouter:
    """Programs that send TO the toolbox (MessageInbox): ws://<toolbox>/connections/<id>/in/<type>?key=...
    find_inbox(id) gives the connection's inbox, or None (no such connection, or it takes no messages).
    The key is in the address because the programs that connect in (Warudo's Send Websocket plugin) have only
    an address field; the failed-request log never writes the query.

    The same address over plain HTTP (GET or POST, his 12-26: a gen 1 Shelly calls a web address on a button
    push): one call is one message. Its text is the body, or else the address's other values as a JSON object
    ("" when there are none). Devices in the home network may call it without signing in
    (RemoteLoginMiddleware): the key is the lock."""
    router = APIRouter()

    @router.api_route("/connections/{connection_id}/in/{kind}", methods=["GET", "POST"])
    async def inbound_call(request: Request, connection_id: str, kind: str) -> PlainTextResponse:
        inbox = find_inbox(connection_id)
        refusal = "no such connection takes messages" if inbox is None else \
            inbox.refusal(request.query_params.get("key", ""))
        if refusal:
            log.info("inbound call %s/%s refused: %s", connection_id, kind, refusal)
            return PlainTextResponse(refusal, status_code=403)
        body = (await request.body()).decode("utf-8", errors="replace")
        values = {name: value for name, value in request.query_params.items() if name != "key"}
        text = body or (json.dumps(values, ensure_ascii=False) if values else "")
        inbox.opened(kind)
        try:
            inbox.received(kind, text)
        finally:
            inbox.closed(kind)
        return PlainTextResponse("ok")

    @router.websocket("/connections/{connection_id}/in/{kind}")
    async def inbound_socket(socket: WebSocket, connection_id: str, kind: str) -> None:
        inbox = find_inbox(connection_id)
        refusal = "no such connection takes messages" if inbox is None else \
            inbox.refusal(socket.query_params.get("key", ""))
        if refusal:
            log.info("inbound line %s/%s refused: %s", connection_id, kind, refusal)
            await socket.close(code=REFUSED, reason=refusal[:120])
            return
        await socket.accept()
        inbox.opened(kind)
        try:
            while True:
                message = await socket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                text = message.get("text")
                if text is None and message.get("bytes") is not None:
                    text = message["bytes"].decode("utf-8", errors="replace")
                if text is not None:
                    inbox.received(kind, text)
        except WebSocketDisconnect:
            pass
        finally:
            inbox.closed(kind)

    return router
