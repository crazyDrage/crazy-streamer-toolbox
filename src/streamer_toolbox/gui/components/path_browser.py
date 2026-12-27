import os
import string
from collections.abc import Callable
from pathlib import Path

from nicegui import ui

MOST_ROWS = 400  # a folder with more shows the first ones and says so


class PathBrowser:
    """A window that walks the toolbox PC's folders and picks a folder or a file (his 12-26: "the text field for
    plugin folder needs a file/folder selection"). It lists the PC the toolbox runs on, so it works from a tablet
    too, where the browser's own picker would show the tablet and never give a path. `files` are the endings of
    files that can be picked (".zip"); `mark(folder)` tells a folder worth a "Pick" button of its own (one with
    plugin.json in it)."""

    def __init__(self, title: str, files: tuple[str, ...] = (), mark: Callable[[Path], bool] = lambda f: False,
                 mark_text: str = "") -> None:
        self._title = title
        self._files = tuple(ending.lower() for ending in files)
        self._mark = mark
        self._mark_text = mark_text

    async def pick(self, start: str = "") -> str | None:
        """The picked path, or None if he closed the window."""
        here: dict[str, Path | None] = {"at": self._start(start)}
        with ui.dialog() as dialog, ui.card().classes("w-[40rem] max-w-full gap-2"):
            ui.label(self._title).classes("text-lg font-semibold")

            @ui.refreshable
            def rows() -> None:
                at = here["at"]
                with ui.row().classes("items-center no-wrap gap-1 w-full"):
                    ui.button(icon="arrow_upward", on_click=lambda: go(self._up(at))) \
                        .props("flat round dense").tooltip("One folder up")
                    ui.label(str(at) if at else "This PC").classes("text-sm font-mono break-all flex-1 min-w-0")
                    if at is not None:
                        ui.button("Use this folder", icon="check", on_click=lambda: dialog.submit(str(at))) \
                            .props("unelevated no-caps dense")
                with ui.scroll_area().classes("w-full h-[24rem] border rounded"):
                    entries, more = self._entries(at)
                    if not entries:
                        ui.label("Nothing to pick here.").classes("text-sm opacity-60 p-2")
                    for path, is_folder in entries:
                        with ui.row().classes("items-center no-wrap gap-2 w-full px-1 cursor-pointer hover:bg-white/5"
                                              " rounded"):
                            marked = is_folder and self._safe_mark(path)
                            icon = "extension" if marked else ("folder" if is_folder else "folder_zip")
                            ui.icon(icon).classes("text-primary" if marked else "opacity-70")
                            name = ui.label(path.name or str(path)).classes("text-sm flex-1 min-w-0 break-all")
                            if is_folder:
                                name.on("click", lambda _, p=path: go(p))
                            else:
                                name.on("click", lambda _, p=path: dialog.submit(str(p)))
                            if marked and self._mark_text:
                                ui.badge(self._mark_text).props("color=primary")
                            if marked or not is_folder:
                                ui.button("Pick", on_click=lambda _, p=path: dialog.submit(str(p))) \
                                    .props("flat no-caps dense")
                    if more:
                        ui.label(f"Only the first {MOST_ROWS} are shown.").classes("text-xs opacity-60 p-2")

            def go(path: Path | None) -> None:
                here["at"] = path
                rows.refresh()

            rows()
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
        picked = await dialog
        dialog.clear()
        return picked

    def _entries(self, at: Path | None) -> tuple[list[tuple[Path, bool]], bool]:
        """Folders first, then the files that can be picked, by name; (path, is a folder)."""
        if at is None:
            return [(drive, True) for drive in self.drives()], False
        try:
            children = list(os.scandir(at))
        except OSError:
            return [], False
        found: list[tuple[Path, bool]] = []
        for entry in children:
            if entry.name.startswith((".", "$")):
                continue
            try:
                if entry.is_dir():
                    found.append((Path(entry.path), True))
                elif entry.name.lower().endswith(self._files) and self._files:
                    found.append((Path(entry.path), False))
            except OSError:
                continue
        found.sort(key=lambda item: (not item[1], item[0].name.casefold()))
        return found[:MOST_ROWS], len(found) > MOST_ROWS

    def _safe_mark(self, folder: Path) -> bool:
        try:
            return self._mark(folder)
        except OSError:
            return False

    @staticmethod
    def drives() -> list[Path]:
        """Windows: every drive there is (C:\\, D:\\, ...); elsewhere the root."""
        if os.name != "nt":
            return [Path("/")]
        return [Path(f"{letter}:\\") for letter in string.ascii_uppercase if Path(f"{letter}:\\").exists()]

    @staticmethod
    def _up(at: Path | None) -> Path | None:
        if at is None or at.parent == at:
            return None  # a drive's top: the list of drives
        return at.parent

    @staticmethod
    def _start(start: str) -> Path | None:
        text = str(start or "").strip().strip('"')
        path = Path(text).expanduser() if text else Path.home()
        while not path.is_dir() and path.parent != path:
            path = path.parent  # a typed file or a folder that is gone: the nearest folder that is there
        return path if path.is_dir() else Path.home()
