import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from streamer_toolbox.connections.streamavatars_connection import StreamAvatarsConnection

log = logging.getLogger(__name__)


def build_stream_avatars_router(connection: StreamAvatarsConnection) -> APIRouter:
    """Stream Avatars' Lua script asks here: POST /connections/streamavatars/ask?key=... with a JSON question
    {"question", ...} (StreamAvatarsBank); the reply is the answer, or {"error"}. HTTP and not a websocket: in
    Stream Avatars a socket's answer never reaches the bank function waiting for it (tried 12-22). The key is in
    the address like the other programs that call in; the failed-request log never writes the query."""
    router = APIRouter()

    @router.post("/connections/streamavatars/ask")
    async def ask(request: Request) -> dict[str, Any]:
        refusal = connection.refusal(request.query_params.get("key", ""))
        if refusal:
            log.info("Stream Avatars' script refused: %s", refusal)
            raise HTTPException(status_code=403, detail=refusal)
        try:
            data = json.loads(await request.body() or b"{}")
        except ValueError:
            return {"error": "not JSON"}
        if not isinstance(data, dict):
            return {"error": "not a JSON object"}
        try:
            return await connection.answer(str(data.get("question") or ""), data)
        except Exception as e:  # Mix It Up closed, an unknown question: the script gets the words
            log.warning("Stream Avatars asked %s: %s", data.get("question"), e)
            return {"error": str(e) or type(e).__name__}

    return router
