from nicegui import ui

from streamer_toolbox.core.exports.export_finder import ExportFinder
from streamer_toolbox.gui.components.export_window import ExportWindow
from streamer_toolbox.gui.components.import_window import ImportWindow
from streamer_toolbox.gui.components.wip_mark import WIP, WipMark

GROUPS = {"alert": "Alerts", "widget": "Widgets", "flow": "Flows", "event": "Events", "page": "Live pages"}
NO_FOLDER = "No folder"  # the Flows page's name for the flows outside a folder


class ExportPanel:
    """Settings → Export / Import (his round 86 answer: "an export/import section in the settings ... for now").
    Export: he ticks alerts, widgets, flows or events (flows in their folders, a whole folder with one tick: his
    round 98); the export window (ExportWindow) lists everything connected to untick and saves a file or copies
    text. Import: a file or pasted text (ImportWindow)."""

    def __init__(self, finder: ExportFinder, exporter: ExportWindow, importer: ImportWindow) -> None:
        self._finder = finder
        self._exporter = exporter
        self._importer = importer

    def build(self) -> None:
        picked: set[tuple[str, str]] = set()  # this page's own ticks: every open window has its own
        find = {"text": ""}

        def tick(keys: list[tuple[str, str]], on: bool) -> None:
            for key in keys:
                (picked.add if on else picked.discard)(key)
            choices.refresh()

        def ticks(keys: list[tuple[str, str]]) -> str:
            count = sum(key in picked for key in keys)
            return f", {count} ticked" if count else ""

        @ui.refreshable
        def choices() -> None:
            with ui.column().classes("w-full gap-1 max-h-[60vh] overflow-auto pr-2"):
                for kind, items in self._finder.choices().items():
                    shown = [(key, title) for key, title in items if find["text"] in title.casefold()]
                    if not shown:
                        continue
                    keys = [(kind, key) for key, _ in items]
                    opened = bool(find["text"]) or any(key in picked for key in keys)
                    with ui.expansion(f"{GROUPS[kind]} ({len(items)}){ticks(keys)}", value=opened) \
                            .props("dense").classes("w-full"):
                        if kind == "flow":
                            folders(shown)
                            continue
                        for key, title in shown:
                            ui.checkbox(title, value=(kind, key) in picked,
                                        on_change=lambda e, k=(kind, key): tick([k], e.value)).props("dense")

        def folders(shown: list[tuple[str, str]]) -> None:
            """The flows in their folders: the folder's own tick takes all of them (his round 98: "It should be
            possible to export the whole flow folder, too")."""
            visible = {key for key, _ in shown}
            for folder, flows in self._finder.flow_folders().items():
                flows = [(key, title) for key, title in flows if key in visible]
                if not flows:
                    continue
                keys = [("flow", key) for key, _ in flows]
                every = all(key in picked for key in keys)
                some = any(key in picked for key in keys)
                with ui.row().classes("w-full items-center no-wrap gap-1 pl-2"):
                    ui.checkbox(value=True if every else None if some else False,
                                on_change=lambda e, k=keys: tick(k, bool(e.value))) \
                        .props("dense").tooltip("The whole folder")
                    with ui.expansion(f"{folder or NO_FOLDER} ({len(flows)}){ticks(keys)}",
                                      icon="folder" if folder else "folder_off",
                                      value=bool(find["text"]) or (some and not every)) \
                            .props("dense").classes("flex-1 min-w-0"):
                        for key, title in flows:
                            ui.checkbox(title, value=("flow", key) in picked,
                                        on_change=lambda e, k=("flow", key): tick([k], e.value)) \
                                .props("dense").classes("pl-4")

        def search(text: str | None) -> None:
            find["text"] = (text or "").casefold()
            choices.refresh()

        def clear() -> None:
            picked.clear()
            choices.refresh()

        with ui.row().classes("w-full items-center gap-2"):
            WipMark.build()
            ui.label(WIP).classes("text-sm opacity-80")
        with ui.row().classes("w-full gap-4 items-start"):
            with ui.column().classes("flex-1 min-w-[18rem] gap-2"):
                ui.label("Export").classes("text-lg font-semibold")
                ui.label("Tick what you want to give away or keep. What it is connected to (its event, the flow "
                         "that sends it, the flows that flow uses, files) comes along: you see the list before "
                         "saving it as a file or copying it as text for a chat.").classes("text-sm opacity-80")
                ui.input("Find", on_change=lambda e: search(e.value)).props("dense outlined clearable") \
                    .classes("w-full")
                choices()
                with ui.row().classes("gap-2"):
                    ui.button("Next: what comes along", icon="arrow_forward",
                              on_click=lambda: self._exporter.open(list(picked))).props("no-caps unelevated")
                    ui.button("Clear", on_click=clear).props("no-caps flat")
            with ui.column().classes("flex-1 min-w-[18rem] gap-2"):
                ui.label("Import").classes("text-lg font-semibold")
                ui.label("A file a toolbox exported, or the text someone copied with Copy as text. Before anything "
                         "changes, you see what is in it and pick what happens to things you have already.") \
                    .classes("text-sm opacity-80")
                self._importer.build(choices.refresh)
