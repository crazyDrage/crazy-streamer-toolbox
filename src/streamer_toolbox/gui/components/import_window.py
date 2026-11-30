from collections.abc import Awaitable, Callable
from typing import Any

from nicegui import ui

from streamer_toolbox.core.exports.export_importer import ExportImporter
from streamer_toolbox.core.exports.export_reader import ACCEPTS, ExportReader
from streamer_toolbox.core.exports.import_row import CHOICES, TAKEN
from streamer_toolbox.core.exports.toolbox_export import ToolboxExport
from streamer_toolbox.gui.components.closed_dialog import closed_dialog
from streamer_toolbox.gui.components.export_window import size

WARNING = "What someone else made can do everything your own can: look at its flows before you switch on what " \
          "you don't know."
Changed = Callable[[], Any]
Handle = Callable[[ToolboxExport, Changed], Awaitable[bool]]  # what is done with it; True: it was imported


class ImportWindow:
    """Import from a file or pasted text (his round 98: "File and clipboard (JSON)"): a .toolbox file, its text
    form from a chat, or an older flow export (ExportReader). Before anything changes, review() lists each part
    as new, the same as his, or taken (Replace / Keep both / Skip) and what the export needs but can't bring;
    Import brings it in (ExportImporter). `changed` runs after an import, to redraw the page."""

    def __init__(self, importer: ExportImporter) -> None:
        self._importer = importer

    @property
    def importer(self) -> ExportImporter:
        return self._importer

    def build(self, changed: Changed, handle: Handle | None = None) -> None:
        """The two ways in, on a page (Settings → Export / Import). handle: what is done with what he picked or
        pasted (an edit page asks first); review() when none."""
        handle = handle or self.review
        ui.upload(on_upload=lambda e: self._uploaded(e, changed, handle), auto_upload=True, max_files=1) \
            .props(f'accept="{ACCEPTS}" flat bordered label="From a file: press + to pick it, or drop it here"') \
            .classes("w-full")
        text = ui.textarea("Or paste the text here", placeholder="The text someone copied with Copy as text") \
            .props("dense outlined").classes("w-full").style("max-height: 12rem")
        with ui.row().classes("gap-2"):
            ui.button("Paste", icon="content_paste", on_click=lambda: self._paste(text)).props("no-caps flat") \
                .tooltip("Takes what you copied (the browser may ask first)")
            ui.button("Import the text", icon="file_download",
                      on_click=lambda: self._text(text, changed, handle)).props("no-caps unelevated")
        ui.label(WARNING).classes("text-xs opacity-60")

    async def open(self, changed: Changed, handle: Handle | None = None, about: str = "") -> None:
        """The same in a window (an Import button somewhere else)."""
        with ui.dialog() as dialog, ui.card().classes("w-[32rem] max-w-full gap-3"):
            ui.label("Import").classes("text-lg font-semibold")
            ui.label(about or "A file a toolbox exported, or the text someone copied with Copy as text.") \
                .classes("text-sm opacity-80")

            async def done() -> None:
                dialog.close()
                await _call(changed)

            self.build(done, handle)
            with ui.row().classes("w-full justify-end"):
                ui.button("Close", on_click=dialog.close).props("no-caps flat")
        dialog.on("hide", lambda: closed_dialog(dialog))
        dialog.open()

    async def _uploaded(self, e, changed: Changed, handle: Handle) -> None:
        try:
            export = ExportReader.file(await e.file.read(), e.file.name)
        except ValueError as error:
            ui.notify(f"Not imported: {error}", type="negative", multi_line=True)
            return
        finally:
            e.sender.reset()
        await handle(export, changed)

    async def _text(self, area: ui.textarea, changed: Changed, handle: Handle) -> None:
        try:
            export = ExportReader.text(area.value or "")
        except ValueError as error:
            ui.notify(f"Not imported: {error}", type="negative", multi_line=True)
            return
        if await handle(export, changed):
            area.set_value("")

    @staticmethod
    async def _paste(area: ui.textarea) -> None:
        try:
            text = await ui.clipboard.read()
        except Exception:  # a browser that doesn't let a page read it (a phone over the network)
            text = None
        if text:
            area.set_value(text)
        else:
            ui.notify("The browser didn't give the clipboard: click into the field and press Ctrl+V.",
                      type="info", multi_line=True)

    async def review(self, export: ToolboxExport, changed: Changed) -> bool:
        """What is in it and what happens to each part; True when it was imported."""
        try:
            rows = self._importer.rows(export)
            needs = self._importer.needs(export)
        except ValueError as error:
            ui.notify(f"Not imported: {error}", type="negative", multi_line=True)
            return False
        picked = {row.id: row.choice for row in rows if row.state == TAKEN}
        with ui.dialog() as dialog, ui.card().classes("w-[40rem] max-w-full gap-2"):
            ui.label(f'Import "{export.title}"').classes("text-lg font-semibold")
            if export.description:
                ui.label(export.description).classes("text-sm whitespace-pre-line")
            ui.label(f"Made with toolbox {export.app_version}. {len(rows)} things, "
                     f"{len(export.files)} files ({size(export.size())}).").classes("text-sm opacity-80")
            with ui.column().classes("w-full gap-1 max-h-[50vh] overflow-auto"):
                for row in rows:
                    with ui.row().classes("w-full items-center no-wrap gap-2"):
                        with ui.column().classes("gap-0 flex-1 min-w-0"):
                            ui.label(row.label).classes("text-sm")
                            ui.label(row.said).classes("text-xs " + ("text-warning" if row.state == TAKEN
                                                                     else "opacity-60"))
                        if row.state == TAKEN:
                            ui.select({c: CHOICES[c] for c in row.choices}, value=row.choice,
                                      on_change=lambda ev, r=row: picked.__setitem__(r.id, ev.value)) \
                                .props("dense outlined").classes("w-52")
            if needs:
                ui.label("Needs, not inside:").classes("text-sm font-medium")
                for line in needs:
                    ui.label(f"• {line}").classes("text-xs")
            ui.label("Keep both: the copy gets a new name; a flow comes without its triggers and an alert "
                     "switched off, so nothing plays twice.").classes("text-xs opacity-60")
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("no-caps flat")
                ui.button("Import", icon="file_download", on_click=lambda: dialog.submit(True)) \
                    .props("no-caps unelevated")
        go = await dialog
        closed_dialog(dialog)
        if not go:
            return False
        try:
            said = self._importer.run(export, picked)
        except (ValueError, OSError) as error:
            ui.notify(f"Import stopped: {error}", type="negative", multi_line=True)
            return False
        self.done(export.title, said)
        await _call(changed)
        return True

    @staticmethod
    def done(title: str, said: list[str]) -> None:
        with ui.dialog() as done, ui.card().classes("w-[32rem] max-w-full gap-1"):
            ui.label(f'"{title}" imported').classes("text-lg font-semibold")
            for line in said:
                ui.label(line).classes("text-sm")
            with ui.row().classes("w-full justify-end"):
                ui.button("OK", on_click=done.close).props("no-caps unelevated")
        done.on("hide", lambda: closed_dialog(done))
        done.open()


async def _call(changed: Changed) -> None:
    result = changed()
    if isinstance(result, Awaitable):
        await result
