from collections.abc import Callable
from typing import Any

from nicegui import ui

SHOWN = 100  # buttons drawn at once: a chat can have thousands of names, the search finds the rest


class PickList:
    """A list to pick one item from: big buttons (answered mid-stream, often on a phone or tablet) under a search.
    A tap only selects; the Pick button below sends it (his 12-22: "select an item and confirm after, to prevent
    selecting the wrong name"). More than SHOWN matches: the first ones, with a line that says how many are left out.
    Enter selects the first match; Enter again on that same one picks it."""

    def __init__(self, items: list[Any], on_pick: Callable[[Any], None]) -> None:
        self._items = [(shown_as(item), item) for item in items]
        self._on_pick = on_pick
        self._search = ""
        self.selected: int | None = None  # a place in the list: two equal names stay two

    def build(self) -> None:
        if not self._items:
            ui.label("The list is empty").classes("opacity-70")
            return
        search = ui.input(placeholder="Search", on_change=self._searched) \
            .props("clearable dense outlined").classes("w-full")
        # no debounce on the search: Enter right after typing must see what was typed
        search.on("keydown.enter", self._enter)
        # only with a mouse: on a phone or tablet the keyboard would cover the list
        ui.run_javascript(f"if (matchMedia('(pointer: fine)').matches) "
                          f"setTimeout(() => document.getElementById('{search.html_id}')?.focus(), 400)")
        self._buttons()
        self._pick_button()

    def matches(self) -> list[tuple[int, str, Any]]:
        return [(at, text, item) for at, (text, item) in enumerate(self._items) if self._search in text.casefold()]

    def select(self, at: int) -> None:
        self.selected = at
        self._buttons.refresh()
        self._pick_button.refresh()

    def confirm(self) -> None:
        if self.selected is not None:
            self._on_pick(self._items[self.selected][1])

    def _searched(self, event: Any) -> None:
        self._search = str(event.value or "").strip().casefold()
        self._buttons.refresh()

    def _enter(self) -> None:
        found = self.matches() if self._search else []  # Enter with nothing typed picks nobody by accident
        if not found:
            return
        if self.selected == found[0][0]:
            self.confirm()
        else:
            self.select(found[0][0])

    @ui.refreshable_method
    def _buttons(self) -> None:
        found = self.matches()
        with ui.column().classes("w-full max-h-[50vh] overflow-y-auto flex-nowrap gap-2"):
            for at, text, _ in found[:SHOWN]:
                chosen = at == self.selected
                with ui.button(icon="check" if chosen else None, on_click=lambda at=at: self.select(at)) \
                        .props(f"{'unelevated color=primary' if chosen else 'outline'} no-caps align=left") \
                        .classes("w-full shrink-0") \
                        .style("min-height: 3rem"):  # the theme's dense button height wins over a class
                    ui.label(text or "(empty)").classes("text-left text-base break-words min-w-0")
            if not found:
                ui.label("Nothing found").classes("opacity-70")
            if len(found) > SHOWN:
                ui.label(f"{len(found) - SHOWN} more: use the search").classes("opacity-70")

    @ui.refreshable_method
    def _pick_button(self) -> None:
        if self.selected is None:
            ui.button("Tap a name first", icon="touch_app").props("disable unelevated no-caps size=lg") \
                .classes("w-full h-14")
            return
        text = self._items[self.selected][0] or "(empty)"
        ui.button(f"Pick {text}", icon="check", on_click=self.confirm) \
            .props("color=positive unelevated no-caps size=lg").classes("w-full h-14 ellipsis")


def shown_as(item: Any) -> str:
    """An item as one line: an object as its values with their names, everything else as text."""
    if isinstance(item, dict):
        return " · ".join(f"{name}: {value}" for name, value in item.items())
    return str(item)
