from nicegui import ui

from streamer_toolbox.core.exports.export_part import KINDS
from streamer_toolbox.core.exports.toolbox_export import ToolboxExport
from streamer_toolbox.gui.components.closed_dialog import closed_dialog
from streamer_toolbox.gui.components.export_window import ExportWindow
from streamer_toolbox.gui.components.import_window import Changed, ImportWindow

REPLACE, NORMAL = "replace", "normal"


class ItemExchange:
    """Export and Import for one alert, widget or event (his round 98: "there should be an import/export button
    for the current item"; "right click Event/alert/widget: It should have an option for export"). Import asks
    each time (his answer: "Ask if it is a normal import or the settings should be replaced"): replaced, the
    open one takes the settings and keeps its name and connections (ExportImporter.replace_settings)."""

    def __init__(self, exporter: ExportWindow, importer: ImportWindow) -> None:
        self._exporter = exporter
        self._importer = importer

    def buttons(self, kind: str, key: str, title: str, changed: Changed) -> None:
        """Export and Import, for the top of an edit page."""
        what = KINDS.get(kind, kind).lower()
        ui.button("Export", icon="ios_share", on_click=lambda: self._exporter.open([(kind, key)], title)) \
            .props("no-caps outline dense").tooltip(f"This {what} (and what it is connected to) as a file or as "
                                                    "text for a chat")
        ui.button("Import", icon="file_download", on_click=lambda: self.import_into(kind, key, title, changed)) \
            .props("no-caps outline dense").tooltip(f"From a file or pasted text: its settings for this {what}, "
                                                    "or a normal import (you pick after)")

    def menu_item(self, kind: str, key: str, title: str) -> None:
        """Export in a right-click menu (inside a ui.context_menu)."""
        ui.menu_item("Export", on_click=lambda: self._exporter.open([(kind, key)], title)).props("dense")

    def context_menu(self, kind: str, key: str, title: str) -> None:
        """A right-click menu with Export on the element being built (a card or a row)."""
        with ui.context_menu():
            self.menu_item(kind, key, title)

    async def import_into(self, kind: str, key: str, title: str, changed: Changed) -> None:
        async def handle(export: ToolboxExport, after: Changed) -> bool:
            how = await self._ask(export, kind, title)
            if how == NORMAL:
                return await self._importer.review(export, after)
            if how != REPLACE:
                return False
            try:
                said = self._importer.importer.replace_settings(export, kind, key)
            except (ValueError, OSError) as error:
                ui.notify(f"Not imported: {error}", type="negative", multi_line=True)
                return False
            ui.notify(said, type="positive", multi_line=True)
            result = after()
            if hasattr(result, "__await__"):
                await result
            return True

        await self._importer.open(changed, handle, f"A file a toolbox exported, or the text someone copied with "
                                                   f"Copy as text. You pick after: its settings for {title}, or a "
                                                   f"normal import.")

    @staticmethod
    async def _ask(export: ToolboxExport, kind: str, title: str) -> str | None:
        what = KINDS.get(kind, kind).lower()
        has = any(e["kind"] == kind for e in export.entries)
        with ui.dialog() as dialog, ui.card().classes("w-[30rem] max-w-full gap-3"):
            ui.label(f'Import "{export.title}"').classes("text-lg font-semibold")
            if export.description:
                ui.label(export.description).classes("text-sm whitespace-pre-line")
            with ui.column().classes("w-full gap-2"):
                replace = ui.button(f"Its settings for {title}", icon="published_with_changes",
                                    on_click=lambda: dialog.submit(REPLACE)).props("no-caps unelevated") \
                    .classes("w-full")
                ui.label(f"{title} keeps its name and what it is connected to; everything else comes from the "
                         f"{what} in it." if has else f"There is no {what} in it.").classes("text-xs opacity-70")
                if not has:
                    replace.disable()
                ui.button("Normal import", icon="file_download", on_click=lambda: dialog.submit(NORMAL)) \
                    .props("no-caps outline").classes("w-full")
                ui.label("Adds what is in it; for things you have already, you pick Replace, Keep both or Skip.") \
                    .classes("text-xs opacity-70")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("no-caps flat")
        how = await dialog
        closed_dialog(dialog)
        return how
