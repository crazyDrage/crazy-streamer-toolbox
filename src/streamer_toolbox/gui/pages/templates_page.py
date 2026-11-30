from nicegui import ui

from streamer_toolbox.core.templates.template import Template
from streamer_toolbox.core.templates.template_library import TemplateLibrary
from streamer_toolbox.gui.components.export_window import ExportWindow
from streamer_toolbox.gui.components.import_window import ImportWindow
from streamer_toolbox.gui.components.sure_to_delete import sure_to_delete


class TemplatesPage:
    """Templates, the tab before Learn (his round 98: "before the Learn page should be a template page ... a list
    of finished flows, which can be used from other users. Every template should have a Title, description, and
    a button to import the template"). The toolbox's own first, then his own (Export → Save as template). Import
    is the normal import window: what is in it, and what happens to things he has already."""

    def __init__(self, library: TemplateLibrary, importer: ImportWindow, exporter: ExportWindow) -> None:
        self._library = library
        self._importer = importer
        self._exporter = exporter

    @ui.refreshable_method
    def build(self) -> None:
        ui.label("Finished flows, overlays and Live pages to start from. Import shows what is in one before "
                 "anything changes; what needs a plugin, a connection or a Twitch reward is said there too.") \
            .classes("text-sm opacity-80")
        templates = self._library.all()
        shipped = [t for t in templates if t.shipped]
        own = [t for t in templates if not t.shipped]
        ui.label("Come with the toolbox").classes("text-lg font-semibold")
        if not shipped:
            ui.label("None yet.").classes("text-sm opacity-60")
        self._grid(shipped)
        ui.label("Yours").classes("text-lg font-semibold pt-2")
        if not own:
            ui.label("Save your own: Export (a flow, an alert, a Live page, Settings → Export / Import, ...) → Save "
                     "as template. A template is a normal export with a name and what it is.") \
                .classes("text-sm opacity-60")
        self._grid(own)

    def _grid(self, templates: list[Template]) -> None:
        with ui.element("div").classes("grid gap-3 w-full md:grid-cols-2 xl:grid-cols-3 items-stretch"):
            for template in templates:
                self._card(template)

    def _card(self, template: Template) -> None:
        with ui.card().classes("w-full gap-2"):
            with ui.row().classes("items-center no-wrap w-full gap-2"):
                ui.icon("verified" if template.shipped else "bookmark").classes("text-xl text-primary") \
                    .tooltip("Comes with the toolbox" if template.shipped else "Yours")
                ui.label(template.title).classes("text-lg font-semibold flex-1 min-w-0 break-words")
            ui.label(template.description or "(no description)") \
                .classes("text-sm whitespace-pre-line" + ("" if template.description else " opacity-60"))
            ui.label(template.inside).classes("text-xs opacity-60")
            ui.space()
            with ui.row().classes("items-center gap-2"):
                ui.button("Import", icon="file_download", on_click=lambda: self._import(template)) \
                    .props("no-caps unelevated")
                if not template.shipped:
                    ui.button("Copy as text", icon="content_copy",
                              on_click=lambda: self._exporter.copy(self._library.export(template.id))) \
                        .props("no-caps flat").tooltip("To give it to someone in a chat")
                    ui.button(icon="delete", on_click=lambda: self._delete(template)).props("flat round dense") \
                        .tooltip("Delete this template (what you imported from it stays)")

    async def _import(self, template: Template) -> None:
        try:
            export = self._library.export(template.id)
        except (OSError, ValueError) as error:
            ui.notify(f"Not imported: {error}", type="negative", multi_line=True)
            return
        await self._importer.review(export, lambda: None)

    async def _delete(self, template: Template) -> None:
        if await sure_to_delete(f"Delete the template {template.title}?",
                                f"Deletes {template.path}. What you imported from it stays."):
            self._library.delete(template.id)
            self.build.refresh()
