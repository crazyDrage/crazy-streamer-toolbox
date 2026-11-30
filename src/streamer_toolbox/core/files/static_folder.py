import re
from pathlib import Path
from urllib.parse import quote

from streamer_toolbox.core.files.write_whole import write_whole

ROUTE = "/toolbox/static"  # + /<file>, subfolders too: /toolbox/static/icons/mod.png
MOST_BYTES = 50 * 1024 * 1024  # an upload bigger than this isn't taken (a file put in by hand may be bigger)
NOT_IN_NAME = re.compile(r"[^\w .()+-]")


class StaticFolder:
    """A folder whose files the toolbox serves as they are (his 11-30: "a folder for static resources"), e.g. a mod
    icon for Event · Send chat at /toolbox/static/mod.png. Files are put in by hand or uploaded in Settings →
    Static files; subfolders count. Hidden files and folders (a name starting with .) aren't served, nor is
    anything outside the folder (../)."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def file(self, path: str) -> Path | None:
        """The file at /toolbox/static/<path>, None when there is none (or it isn't one to serve)."""
        parts = [p for p in str(path or "").replace("\\", "/").split("/") if p]
        if not parts or any(p in (".", "..") or p.startswith(".") or ":" in p for p in parts):
            return None
        root = self.folder.resolve()
        found = root.joinpath(*parts).resolve()
        if not found.is_relative_to(root) or not found.is_file():
            return None
        return found

    def files(self) -> list[str]:
        """Every file it serves, as its path in the folder (icons/mod.png), sorted."""
        if not self.folder.is_dir():
            return []
        root = self.folder.resolve()
        found = []
        for path in root.rglob("*"):
            inside = path.relative_to(root).as_posix()
            if path.is_file() and self.file(inside) == path.resolve():
                found.append(inside)
        return sorted(found, key=str.casefold)

    @staticmethod
    def address(inside: str) -> str:
        """Where an overlay loads a file: /toolbox/static/icons/mod%20big.png."""
        return f"{ROUTE}/{quote(inside)}"

    def add(self, name: str, data: bytes) -> str:
        """An uploaded file, kept under its name (a file with that name is replaced). Gives its path inside."""
        # only the name, after a / or a \ on every system (Linux's Path keeps C:\fake\mod.png whole)
        clean = NOT_IN_NAME.sub("_", str(name or "").replace("\\", "/").rsplit("/", 1)[-1]).strip(" .")
        if not clean:
            raise ValueError("the file has no name")
        if len(data) > MOST_BYTES:
            raise ValueError(f"bigger than {MOST_BYTES // (1024 * 1024)} MB")
        self.folder.mkdir(parents=True, exist_ok=True)
        write_whole(self.folder / clean, data)
        return clean

    def remove(self, inside: str) -> None:
        found = self.file(inside)
        if found is not None:
            found.unlink()
