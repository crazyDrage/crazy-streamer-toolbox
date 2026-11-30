from nicegui import ui

from streamer_toolbox.core.files.static_folder import StaticFolder


class StaticFilesPanel:
    """Settings → Static files (his 11-30: "a folder for static resources"): the folder's files, each with the
    address an overlay or a box field loads it from (copy it), upload, delete. Files put in by hand show too."""

    def __init__(self, folder: StaticFolder) -> None:
        self._folder = folder

    def build(self) -> None:
        ui.label("Static files").classes("text-lg font-semibold")
        ui.label("Pictures, sounds and other files the toolbox serves as they are, e.g. a mod icon for Send chat: "
                 "in a flow, the box Media → Static file picks one and gives its address. Subfolders count.").classes("text-sm opacity-80")
        ui.label(f"The folder: {self._folder.folder}. Files put there by hand show up here as well.") \
            .classes("text-xs opacity-60 break-all")

        async def uploaded(e) -> None:
            try:
                inside = self._folder.add(e.file.name, await e.file.read())
            except Exception as error:
                ui.notify(f"Not added: {error}", type="negative", multi_line=True)
                return
            ui.notify(f"Added {inside}", type="positive")
            self._list.refresh()

        ui.upload(on_upload=uploaded, auto_upload=True, multiple=True) \
            .props('flat bordered dense label="Press + to pick files, or drop them here"').classes("w-full")
        with ui.row().classes("items-center gap-2"):
            ui.button("Look again", icon="refresh", on_click=lambda: self._list.refresh()).props("flat no-caps dense")
        self._list()

    @ui.refreshable_method
    def _list(self) -> None:
        files = self._folder.files()
        if not files:
            ui.label("No files yet.").classes("text-sm opacity-60")
        for inside in files:
            address = self._folder.address(inside)
            with ui.row().classes("w-full items-center no-wrap gap-2 py-1"):
                with ui.column().classes("flex-1 min-w-0 gap-0"):
                    ui.label(inside).classes("truncate")
                    ui.label(address).classes("text-xs font-mono opacity-60 truncate")
                ui.button(icon="content_copy", on_click=lambda a=address: self._copy(a)) \
                    .props("flat round dense").tooltip("Copy the address")
                ui.button(icon="open_in_new", on_click=lambda a=address: ui.navigate.to(a, new_tab=True)) \
                    .props("flat round dense").tooltip("Open it")
                ui.button(icon="delete", on_click=lambda i=inside: self._remove(i)) \
                    .props("flat round dense color=negative").tooltip("Delete the file")

    @staticmethod
    def _copy(address: str) -> None:
        ui.clipboard.write(address)
        ui.notify(f"Copied {address}")

    async def _remove(self, inside: str) -> None:
        with ui.dialog() as dialog, ui.card():
            ui.label(f"Delete {inside} from the static folder?")
            ui.label("Overlays and boxes that load it show nothing there then.").classes("text-xs opacity-70")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("flat no-caps")
                ui.button("Delete", on_click=lambda: dialog.submit(True)).props("unelevated no-caps color=negative")
        if await dialog:
            self._folder.remove(inside)
            self._list.refresh()
        dialog.delete()
