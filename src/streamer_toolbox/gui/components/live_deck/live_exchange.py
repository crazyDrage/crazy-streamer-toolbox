from nicegui import ui

from streamer_toolbox.core.exports.export_importer import onto_page
from streamer_toolbox.core.exports.toolbox_export import ToolboxExport
from streamer_toolbox.gui.components.closed_dialog import closed_dialog
from streamer_toolbox.gui.components.export_window import ExportWindow
from streamer_toolbox.gui.components.import_window import Changed, ImportWindow

HERE, AS_IT_WAS = "here", "as_it_was"


class LiveExchange:
    """Export and Import on the Live page (his round 98: "The page itself and every button should get an
    export/import version"). A button's export brings the flow it starts; a page's brings its grid, background
    and buttons. Import on a page asks: the buttons on this page (onto_page), or as it was (their own pages)."""

    def __init__(self, exporter: ExportWindow, importer: ImportWindow) -> None:
        self._exporter = exporter
        self._importer = importer

    async def export_button(self, page: str, index: int, label: str) -> None:
        await self._exporter.open([("button", f"{page}/{index}")], label)

    async def export_page(self, page: str) -> None:
        await self._exporter.open([("page", page)], page)

    async def import_onto(self, page: str, after: Changed) -> None:
        async def handle(export: ToolboxExport, changed: Changed) -> bool:
            buttons = sum(e["kind"] == "button" for e in export.entries)
            how = await self._ask(export, page, buttons) if buttons else AS_IT_WAS
            if how is None:
                return False
            return await self._importer.review(onto_page(export, page) if how == HERE else export, changed)

        await self._importer.open(after, handle, "A file a toolbox exported, or the text someone copied with Copy "
                                                 f"as text: a Live page, buttons, or anything else. Buttons can go "
                                                 f"on the page {page}.")

    @staticmethod
    async def _ask(export: ToolboxExport, page: str, buttons: int) -> str | None:
        pages = [str(e.get("title") or e["key"]) for e in export.entries if e["kind"] == "page"]
        with ui.dialog() as dialog, ui.card().classes("w-[30rem] max-w-full gap-3"):
            ui.label(f'Import "{export.title}"').classes("text-lg font-semibold")
            if export.description:
                ui.label(export.description).classes("text-sm whitespace-pre-line")
            ui.button(f"{buttons} button{'s' * (buttons != 1)} on the page {page}", icon="grid_view",
                      on_click=lambda: dialog.submit(HERE)).props("no-caps unelevated").classes("w-full")
            ui.label("At the first free spots of this page" + (f"; the page {', '.join(pages)} doesn't come"
                                                               if pages else ".")).classes("text-xs opacity-70")
            ui.button("As it was", icon="file_download", on_click=lambda: dialog.submit(AS_IT_WAS)) \
                .props("no-caps outline").classes("w-full")
            ui.label(f"The page {', '.join(pages)} with its look and its buttons where they were" if pages else
                     "The buttons on the page they were on where it was made (made here if it isn't)") \
                .classes("text-xs opacity-70")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("no-caps flat")
        how = await dialog
        closed_dialog(dialog)
        return how
