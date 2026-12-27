from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from streamer_toolbox.core.youtube.youtube_plays import YoutubePlays

PAGE = Path(__file__).parent.parent / "gui" / "static" / "youtube" / "player.html"
# YouTube's player wants to know the page it is on (Error 153 without): the address goes along, the path doesn't
HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "strict-origin-when-cross-origin"}


def build_youtube_router(plays: YoutubePlays) -> APIRouter:
    """GET /youtube/player?v=<id>&start=<s>&play=<id>: the page OBS · Play YouTube video puts in a Browser
    source (his 12-23); POST /youtube/state {play, state, seconds, error}: that page telling how it goes.
    No token: like the overlays, the login gate lets this PC in; a report only counts for a play that is open."""
    router = APIRouter()

    @router.get("/youtube/player", response_class=HTMLResponse)
    def player_page() -> HTMLResponse:
        return HTMLResponse(PAGE.read_text(encoding="utf-8"), headers=HEADERS)

    @router.post("/youtube/state")
    def player_state(report: dict[str, Any]) -> dict[str, bool]:
        try:
            seconds = float(report.get("seconds") or 0)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="seconds must be a number") from None
        known = plays.report(str(report.get("play", "")), str(report.get("state", "")), seconds,
                             str(report.get("error", "")))
        return {"known": known}

    return router
