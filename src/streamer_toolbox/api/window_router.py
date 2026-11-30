from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from streamer_toolbox.core.security.remote_access import RemoteAccess
from streamer_toolbox.gui.services.another_app_window import AnotherAppWindow

ROUTE = "/toolbox/window"


class WindowWish(BaseModel):
    path: str
    width: int = 1280
    height: int = 800


def build_window_router(window: AnotherAppWindow) -> APIRouter:
    """POST /toolbox/window {path, width, height}: a toolbox page in one more toolbox window (middle click and
    "Open in new window" in the toolbox window, context_menu.js). {"opened": false} when there is none to open
    it in: the page then opens it the browser's own way. Only for this PC (the window opens on it) and only a
    page of this toolbox; JSON only, so another website can't send it (a browser asks first for that)."""
    router = APIRouter()

    @router.post(ROUTE)
    def open_window(wish: WindowWish, request: Request) -> dict[str, bool]:
        if not RemoteAccess.is_this_pc(request.client.host if request.client else None):
            return {"opened": False}
        if not request.headers.get("content-type", "").startswith("application/json"):
            raise HTTPException(status_code=415, detail="JSON only")
        if not wish.path.startswith("/") or wish.path.startswith("//") or "\\" in wish.path:
            raise HTTPException(status_code=400, detail="a page of this toolbox only")
        url = str(request.base_url).rstrip("/") + wish.path
        return {"opened": window.open(url, wish.width, wish.height)}

    return router
