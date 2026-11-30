import re

from nicegui import ui

from streamer_toolbox.core.exports.export_finder import ExportFinder
from streamer_toolbox.core.exports.export_part import KINDS, ExportPart
from streamer_toolbox.core.exports.toolbox_export import ENDING, TEXT_LIMIT, ToolboxExport
from streamer_toolbox.core.templates.template_library import TemplateLibrary
from streamer_toolbox.gui.components.closed_dialog import closed_dialog
from streamer_toolbox.gui.components.save_as import SaveAs

NEVER = "Never inside: tokens, keys, accounts, passwords."
TYPED = "A widget's settings come along as you typed them: an API key in a widget's field too."
FILE, TEXT, TEMPLATE = "file", "text", "template"


class ExportWindow:
    """The export window every Export button opens (his round 86: everything connected comes along; his round 98:
    "importing and exporting should have 2 options. File and clipboard (JSON)"). It lists what is connected to
    what he picked (ExportFinder), each with why it is there, to untick; then Save as file (.toolbox) or Copy as
    text (one line of JSON for a chat: files inside up to TEXT_LIMIT, bigger → "use the file"), or Save as
    template (the Templates page lists it with its name and what it is)."""

    def __init__(self, finder: ExportFinder, templates: TemplateLibrary | None = None) -> None:
        self._finder = finder
        self._templates = templates

    @property
    def finder(self) -> ExportFinder:
        return self._finder

    async def open(self, picked: list[tuple[str, str]], title: str = "") -> None:
        """picked: (kind, key) of what he started from; title: the export's name to start with."""
        if not picked:
            ui.notify("Tick at least one thing first.", type="warning")
            return
        picked = sorted(picked, key=lambda k: list(KINDS).index(k[0]) if k[0] in KINDS else 99)
        ticked: set[tuple[str, str]] = set()
        unticked: set[tuple[str, str]] = set()
        first = self._finder.connected(picked[:1])[0]
        chosen: list[ExportPart] = []  # the list as the window shows it now
        with ui.dialog() as dialog, ui.card().classes("w-[40rem] max-w-full gap-2"):
            ui.label("Export").classes("text-lg font-semibold")
            name = ui.input("Its name", value=title or (first.title if len(picked) == 1 else "My toolbox things")) \
                .props("dense outlined").classes("w-full")
            about = ui.textarea("What it is (optional)", placeholder="Shown when someone imports it") \
                .props("dense outlined autogrow").classes("w-full")

            @ui.refreshable
            def parts() -> None:
                found = self._finder.connected(picked, ticked, unticked)
                with ui.column().classes("w-full gap-0 max-h-[45vh] overflow-auto"):
                    for part in found:
                        files = self._finder.files_of(part) if part.ticked else {}
                        with ui.row().classes("w-full items-center no-wrap gap-2"):
                            ui.checkbox(value=part.ticked, on_change=lambda e, p=part: tick(p, e.value)) \
                                .props("dense")
                            with ui.column().classes("gap-0 flex-1 min-w-0"):
                                ui.label(part.label).classes("text-sm" + ("" if part.ticked else " opacity-60"))
                                why = part.why + (f" · {len(files)} file{'s' * (len(files) != 1)}" if files else "")
                                ui.label(why).classes("text-xs opacity-60")
                sizes = [path.stat().st_size for p in found if p.ticked for path in self._finder.files_of(p).values()]
                ui.label(f"{sum(p.ticked for p in found)} things, files inside: {len(sizes)} ({size(sum(sizes))})") \
                    .classes("text-sm font-medium")
                chosen[:] = found

            def tick(part: ExportPart, on: bool) -> None:
                (ticked.add if on else ticked.discard)(part.id)
                (unticked.discard if on else unticked.add)(part.id)
                parts.refresh()

            parts()
            ui.label(NEVER).classes("text-xs opacity-70")
            ui.label(TYPED).classes("text-xs opacity-60")
            def as_template() -> None:
                if not (name.value or "").strip() or not (about.value or "").strip():
                    ui.notify("A template needs its name and what it is: the Templates page shows both.",
                              type="warning")
                    return
                dialog.submit(TEMPLATE)

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("no-caps flat")
                if self._templates is not None:
                    ui.button("Save as template", icon="bookmark_add", on_click=as_template) \
                        .props("no-caps flat").tooltip("Listed on the Templates page, to import again or give away")
                ui.button("Copy as text", icon="content_copy", on_click=lambda: dialog.submit(TEXT)) \
                    .props("no-caps outline").tooltip("One line of text to paste in a chat (Discord, ...) or in "
                                                      "another toolbox's Import → Paste text")
                ui.button("Save as file", icon="save", on_click=lambda: dialog.submit(FILE)) \
                    .props("no-caps unelevated").tooltip(f"A {ENDING} file with everything inside")
        how = await dialog
        closed_dialog(dialog)
        if how is None:
            return
        export = self._finder.export((name.value or "").strip() or first.title, chosen)
        export.description = (about.value or "").strip()
        if how == TEXT:
            self.copy(export)
        elif how == TEMPLATE and self._templates is not None:
            made = self._templates.save(export)
            ui.notify(f"Template {made.title} saved: Templates lists it", type="positive")
        else:
            await self.save(export)

    @staticmethod
    def copy(export: ToolboxExport) -> None:
        text = export.to_text()
        if len(text) > TEXT_LIMIT:
            ui.notify(f"Too big for the clipboard ({size(len(text))} of text with its files): use Save as file.",
                      type="warning", multi_line=True, timeout=10000, close_button="OK")
            return
        ui.clipboard.write(text)
        ui.notify(f"Copied: {export.title} ({len(text):,} characters). Paste it in a chat, or in another "
                  "toolbox's Import → Paste text.", type="positive", multi_line=True)

    @staticmethod
    async def save(export: ToolboxExport) -> None:
        file = (re.sub(r"[^A-Za-z0-9_.-]+", "_", export.title).strip("._") or "export") + ENDING
        if await SaveAs.content(export.to_bytes(), file, "application/zip"):
            ui.notify(f"{file}: {len(export.entries)} things, {len(export.files)} files", type="positive")


def size(count: int) -> str:
    return f"{count / 1024 ** 2:.1f} MB" if count >= 1024 ** 2 else f"{count / 1024:.0f} KB" if count else "0 KB"
