from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from streamer_toolbox.core.media.media_buffer import (BOX_PLACE, FLOW_PLACE, GROUP, OLD_BOX_PLACE,
                                                      OLD_SHARED_PLACE, ROUTE, MediaBuffer)


def build_media_router(buffer: MediaBuffer) -> APIRouter:
    """Files the media buffer keeps (box "Keep media locally"), for overlays and OBS (his 11-15: a box's own
    address; his 12-01: a group of its own): GET /toolbox/media/flow/<flow>/<box id>/<file> and
    /toolbox/media/box/<kind>/group/<folder>/<file> (the addresses from before, /flows/box/... and /shared/...,
    still work);
    <file> = latest.png gives the newest. Only files of a folder's index; nothing is downloaded on a request.
    The file is only shown, never run (sandbox, nosniff), and an overlay may keep it a day (latest: never)."""
    router = APIRouter()

    def answer(path: Path | None, file: str) -> FileResponse:
        if path is None:
            raise HTTPException(status_code=404, detail="the toolbox keeps no such file")
        cache = "no-cache" if file.startswith("latest") else "max-age=86400"
        return FileResponse(path, headers={"Cache-Control": cache, "X-Content-Type-Options": "nosniff",
                                           "Content-Security-Policy": "sandbox"})

    @router.get(f"{ROUTE}/{FLOW_PLACE}/{{flow}}/{{box}}/{{file}}")
    @router.get(f"{ROUTE}/{OLD_BOX_PLACE}/{{flow}}/{{box}}/{{file}}")
    def of_box(flow: str, box: str, file: str) -> FileResponse:
        return answer(buffer.find_for_box(flow, box, file), file)

    @router.get(f"{ROUTE}/{BOX_PLACE}/{{kind}}/{GROUP}/{{folder}}/{{file}}")
    def of_group(kind: str, folder: str, file: str) -> FileResponse:
        return answer(buffer.find_in_group(kind, folder, file), file)

    @router.get(f"{ROUTE}/{OLD_SHARED_PLACE}/{{folder}}/{{file}}")
    def shared(folder: str, file: str) -> FileResponse:
        return answer(buffer.find_shared(folder, file), file)

    return router
