from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from streamer_toolbox.core.files.static_folder import ROUTE, StaticFolder

# any page may load them (a widget's sandboxed page counts as another site); nosniff: served as its ending says.
# A page from the folder runs its scripts, but sandboxed: never as the toolbox itself (no login, no API).
HEADERS = {"Access-Control-Allow-Origin": "*", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache",
           "Content-Security-Policy": "sandbox allow-scripts"}


def build_static_router(folder: StaticFolder) -> APIRouter:
    """The static folder's files (his 11-30: "a folder for static resources"): GET /toolbox/static/<file>,
    subfolders too. no-cache: a browser asks again (a 304 when unchanged), so a replaced icon shows at once."""
    router = APIRouter()

    @router.get(f"{ROUTE}/{{path:path}}")
    def file(path: str) -> FileResponse:
        found = folder.file(path)
        if found is None:
            raise HTTPException(status_code=404, detail="the static folder has no such file")
        return FileResponse(found, headers=HEADERS)

    return router
