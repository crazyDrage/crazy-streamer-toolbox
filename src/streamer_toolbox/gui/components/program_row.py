import asyncio
import sys

from nicegui import ui

from streamer_toolbox.core.interfaces.connection import Connection
from streamer_toolbox.core.system.connection_programs import ConnectionPrograms
from streamer_toolbox.gui.components.file_dialog import FileDialog

ENDINGS = (".exe",) if sys.platform == "win32" else ()


class ProgramRow:
    """Program on a connection's tab (his 11-22: "get set a path of the software in the connection. An auto
    search would be nice"). Without a path only Add program path: nothing on the PC is looked at before he
    presses it (his 11-22: "We don't search the software to every connection automatically ... I don't want
    look into the private files of the user just because we can"). Pressed: one search (the running programs
    first, then where Windows and Steam keep programs), then the path with Find, Choose, Start and Remove.
    The Start program box uses the same path. While a search runs the row shows only a spinner with
    "Searching for ..." (his 11-22: "While searching it should show a `searching` animation")."""

    def __init__(self, programs: ConnectionPrograms, connection: Connection) -> None:
        self._programs = programs
        self._connection = connection
        self._adding = False  # Add program path pressed: the row shows, also while it is still empty
        self._searching = False  # a search runs: only the spinner shows
        self._holder: ui.column | None = None  # stays while the part is drawn again: notes after a search go here

    def build(self) -> None:
        ui.separator()
        with ui.column().classes("w-full gap-2") as self._holder:
            self._part()

    @ui.refreshable_method
    def _part(self) -> None:
        connection_id, title = self._connection.id, self._connection.title
        ui.label("Program").classes("font-semibold")
        if self._searching:
            with ui.row().classes("items-center gap-3 no-wrap"):
                ui.spinner("dots", size="lg", color="primary")
                with ui.column().classes("gap-0 min-w-0"):
                    ui.label(f"Searching for {title} ...")
                    ui.label("The running programs first, then where Windows and Steam keep programs") \
                        .classes("text-xs opacity-60")
            return
        if not self._programs.path(connection_id) and not self._adding:
            ui.button("Add program path", icon="add", on_click=self._add).props("no-caps outline") \
                .tooltip(f"Looks for {title} on this PC once (the running programs first, then where Windows and "
                         "Steam keep programs); you can also pick it yourself")
            ui.label(f"To start {title} from a flow or a Live button (the box Start program). Nothing on your PC "
                     "is looked at before you press it.").classes("text-xs opacity-60")
            return
        path = ui.input("Where it is", value=self._programs.path(connection_id)).classes("w-full")

        def save() -> None:
            if (path.value or "").strip().strip('"') != self._programs.path(connection_id):
                self._programs.set_path(connection_id, path.value or "")
                path.value = self._programs.path(connection_id)
                ui.notify(f"{title}'s program saved")

        path.on("blur", save)
        path.on("keydown.enter", save)

        async def choose() -> None:
            picked = await FileDialog(ENDINGS).open(path.value or "")
            if picked:
                path.value = picked
                save()

        async def start() -> None:
            save()
            try:
                started, program = await asyncio.to_thread(self._programs.start, connection_id)
            except (OSError, ValueError) as error:
                ui.notify(str(error), type="negative", multi_line=True)
                return
            ui.notify(f"{title} started" if started else f"{title} is running already", type="positive")

        def remove() -> None:
            self._programs.set_path(connection_id, "")
            self._adding = False
            ui.notify(f"{title}'s program path removed")
            self._part.refresh()

        with ui.row().classes("items-center gap-2"):
            ui.button("Find", icon="search", on_click=self._add).props("no-caps outline") \
                .tooltip("Looks again: the running programs first, then where Windows and Steam keep programs")
            ui.button("Choose", icon="folder_open", on_click=choose).props("no-caps outline")
            ui.button("Start", icon="play_arrow", on_click=start).props("no-caps unelevated") \
                .tooltip("Not again when it runs already")
            ui.button(icon="delete", on_click=remove).props("flat round dense").tooltip("Remove the program path")
        ui.label("In a flow or on a Live button: the box Start program. It doesn't wait for the program; nothing "
                 "starts by itself.").classes("text-xs opacity-60")

    async def _add(self) -> None:
        """Add program path or Find: his press is the OK to look. One search with the spinner; found: saved;
        not found: the path stays as it was. Either way the row opens (Choose works either way)."""
        if self._searching:
            return
        self._adding = self._searching = True
        self._part.refresh()
        try:
            found = await asyncio.to_thread(self._programs.find, self._connection.id)
        finally:
            self._searching = False
        with self._holder:
            if found is not None:
                self._programs.set_path(self._connection.id, str(found))
                ui.notify(f"Found: {found}", type="positive", multi_line=True)
            else:
                ui.notify(self._not_found(), type="warning", multi_line=True)
        self._part.refresh()

    def _not_found(self) -> str:
        return (f"{self._connection.title} not found. Choose its program file "
                f"({' or '.join(self._connection.program)}), or start it once and press Find.")
