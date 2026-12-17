from collections.abc import Callable

from nicegui import ui

from streamer_toolbox.gui.services.debug_filter import KINDS, DebugFilter
from streamer_toolbox.gui.services.message_entry import MessageEntry
from streamer_toolbox.gui.services.message_log import MessageLog

# kind → (icon, colour class)
LOOKS = {
    "positive": ("check_circle", "text-positive"),
    "negative": ("error", "text-negative"),
    "warning": ("warning", "text-warning"),
    "ongoing": ("hourglass_top", "opacity-70"),
    "run": ("play_arrow", "opacity-60"),
}
INFO = ("info", "opacity-70")
PARTS = (("kinds", "visibility_off"), ("sources", "person_off"), ("similar", "filter_alt_off"))


def look_of(entry: MessageEntry) -> tuple[str, str]:
    return LOOKS.get(entry.kind, INFO)


class DebugList:
    """The Debug list (his round 81): every message, flow run and box error, newest on top, with a search and
    Clear. Shown in the panel on the right of every page and on its own page (/debug, the pop-out window); it
    looks for new lines once a second while it is open. `is_open` (the panel): closed, it draws no lines at all,
    so a page switch doesn't carry its up to 500 lines and a flow running every second (heart rate) doesn't
    redraw them on every page (his 12-16: "Switching from Live to flows, and return takes a second each").

    The filter (DebugFilter, his 12-16): the filter button hides types and sources; a right-click on a line hides
    lines like it, its source or its type. What is hidden stands above the list, each with how many lines it
    hides and an ✕ to show them again. A line that comes in hidden doesn't draw the list again."""

    def __init__(self, log: MessageLog, hidden: DebugFilter, is_open: Callable[[], bool] | None = None) -> None:
        self._log = log
        self._filter = hidden
        self._search = ""
        self._is_open = is_open
        self._drawn: tuple | None = None  # what the lines show (filter, how many, the newest); None = not drawn
        self._hidden_drawn: tuple | None = None  # what the hidden row shows
        self._target: MessageEntry | None = None  # the line right-clicked last
        self._menu_texts: list[ui.item_section] = []  # the right-click menu's three texts

    def build(self, title: bool = False) -> None:
        """title: the pop-out window's own heading (the panel has its own line with the buttons)."""
        if title:
            ui.label("Debug").classes("font-semibold")
        with ui.row().classes("w-full items-center no-wrap gap-1"):
            ui.input(placeholder="Search", on_change=self._searched).props("dense outlined clearable") \
                .classes("flex-1 min-w-0")
            with ui.button(icon="filter_list").props("flat round dense") \
                    .tooltip("Show or hide types and sources"):
                with ui.menu().props("auto-close=false") as menu:
                    self._filter_menu()
                menu.on("before-show", self._filter_menu.refresh)
            ui.button(icon="delete_sweep", on_click=self._clear).props("flat round dense") \
                .tooltip("Clear the list")
        self._hidden_row()
        with ui.column().classes("w-full gap-0"):
            self._lines()
            with ui.context_menu():
                for part, text in (("similar", "Hide lines like this"), ("sources", "Hide everything from this source"),
                                   ("kinds", "Hide this type")):
                    with ui.menu_item(on_click=lambda p=part: self._hide_target(p)).props("dense"):
                        self._menu_texts.append(ui.item_section(text))
        ui.timer(1.0, self.follow)

    def follow(self) -> None:
        """Draws the lines again when a shown one came, or the filter changed (or it was opened); nothing while
        closed. The hidden row's counts follow the lines that came hidden."""
        if not self._showing():
            return
        shown, hidden = self._split()
        if self._drawn != self._mark(shown):
            self._lines.refresh()
        if self._hidden_drawn != self._hidden_mark(hidden):
            self._hidden_row.refresh()

    def _showing(self) -> bool:
        return self._is_open is None or self._is_open()

    def _split(self) -> tuple[list[MessageEntry], list[MessageEntry]]:
        shown, hidden = [], []
        for entry in self._log.entries():
            (shown if self._filter.shows(entry) else hidden).append(entry)
        if self._search:
            shown = [e for e in shown if self._search in e.text.casefold()]
        return shown, hidden

    def _mark(self, shown: list[MessageEntry]) -> tuple:
        return self._filter.version, self._search, len(shown), id(shown[0]) if shown else None

    def _hidden_mark(self, hidden: list[MessageEntry]) -> tuple:
        return self._filter.version, len(hidden)

    def _searched(self, e) -> None:
        self._search = (e.value or "").strip().casefold()
        self._lines.refresh()

    def _clear(self) -> None:
        self._log.clear()
        self.follow()

    def _changed(self) -> None:
        self.follow()
        self._filter_menu.refresh()

    def _toggle(self, part: str, value: str, shown: bool) -> None:
        if shown:
            self._filter.show(part, value)
        else:
            self._filter.hide(part, value)
        self.follow()

    def _hide_target(self, part: str) -> None:
        entry = self._target
        if entry is None:
            return
        value = {"kinds": self._filter.kind_of, "sources": self._filter.source_of,
                 "similar": self._filter.similar_of}[part](entry)
        self._filter.hide(part, value)
        self._changed()

    def _aim(self, entry: MessageEntry) -> None:
        """A right-click on a line: the menu's items name what they would hide."""
        self._target = entry
        like, source, kind = self._menu_texts
        like.set_text(f"Hide lines like this: {self._filter.similar_of(entry)}")
        source.set_text(f"Hide everything from {self._filter.source_of(entry)}")
        kind.set_text(f"Hide all {KINDS.get(self._filter.kind_of(entry), 'Messages')}")

    @ui.refreshable_method
    def _filter_menu(self) -> None:
        with ui.column().classes("p-2 gap-0 min-w-[220px]"):
            ui.label("Types").classes("text-xs opacity-60")
            hidden_kinds = self._filter.kinds()
            for kind, name in KINDS.items():
                ui.checkbox(name, value=kind not in hidden_kinds,
                            on_change=lambda e, k=kind: self._toggle("kinds", k, e.value)).props("dense")
            ui.separator().classes("my-1")
            ui.label("Sources").classes("text-xs opacity-60")
            hidden_sources = self._filter.sources()
            sources = sorted({self._filter.source_of(e) for e in self._log.entries()} | set(hidden_sources),
                             key=str.casefold)
            if not sources:
                ui.label("None yet").classes("text-xs opacity-60")
            for source in sources:
                ui.checkbox(source, value=source not in hidden_sources,
                            on_change=lambda e, s=source: self._toggle("sources", s, e.value)).props("dense")

    @ui.refreshable_method
    def _hidden_row(self) -> None:
        if not self._showing():
            self._hidden_drawn = None
            return
        _, hidden = self._split()
        self._hidden_drawn = self._hidden_mark(hidden)
        picked = [(part, icon, value) for part, icon in PARTS for value in getattr(self._filter, part)()]
        if not picked:
            return
        counts = {part: {} for part, _ in PARTS}
        for entry in hidden:
            for part, of in (("kinds", self._filter.kind_of), ("sources", self._filter.source_of),
                             ("similar", self._filter.similar_of)):
                counts[part][of(entry)] = counts[part].get(of(entry), 0) + 1
        with ui.row().classes("w-full items-center gap-1"):
            ui.label(f"Hidden: {len(hidden)} lines").classes("text-xs opacity-70")
            for part, icon, value in picked:
                name = KINDS.get(value, value) if part == "kinds" else value
                ui.chip(f"{name} · {counts[part].get(value, 0)}", icon=icon, removable=True,
                        on_value_change=lambda e, p=part, v=value: None if e.value else self._unhide(p, v)) \
                    .props("dense square outline").classes("text-xs max-w-full") \
                    .tooltip("Shown again with the ✕")
            ui.button("Show all", on_click=self._show_all).props("flat dense no-caps size=sm")

    def _unhide(self, part: str, value: str) -> None:
        self._filter.show(part, value)
        self._changed()

    def _show_all(self) -> None:
        self._filter.show_all()
        self._changed()

    @ui.refreshable_method
    def _lines(self) -> None:
        if not self._showing():
            self._drawn = None
            return
        shown, _ = self._split()
        self._drawn = self._mark(shown)
        if not shown:
            text = "Nothing matches" if self._search else "Every line is hidden" if self._log.entries() else "Nothing yet"
            ui.label(text).classes("text-xs opacity-60 p-2")
            return
        with ui.column().classes("w-full gap-0"):
            for entry in shown:
                icon, colour = look_of(entry)
                with ui.row().classes("w-full items-start no-wrap gap-2 py-1 border-b border-[var(--tb-line)]") \
                        .on("contextmenu", lambda _, en=entry: self._aim(en)):
                    ui.label(entry.time).classes("text-xs font-mono opacity-60 shrink-0 pt-px")
                    ui.icon(icon).classes(f"text-sm shrink-0 pt-px {colour}")
                    ui.label(entry.text).classes("text-xs break-words whitespace-pre-line min-w-0")
