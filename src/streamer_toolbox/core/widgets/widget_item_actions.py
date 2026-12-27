from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.widgets.element_design import ElementDesign
from streamer_toolbox.core.widgets.widget_hub import WidgetHub
from streamer_toolbox.core.widgets.widget_store import WidgetStore

NAME = "widget.item"
HOW = {"show": "Show it", "hide": "Hide it", "switch": "Switch (shown ↔ hidden)"}


class WidgetItemActions:
    """The box Widget item (his 12-27: "we need a box to enable and disable parts in the widget ... by item
    name"): shows, hides or switches every piece of one name in a widget made in the widget editor. "item" is
    "<widget>/<piece name>", picked from a list grouped by widget. A piece can start hidden (editor: "Hidden until
    a box shows it"); what a flow did lasts until the toolbox ends."""

    def __init__(self, widgets: WidgetStore, hub: WidgetHub) -> None:
        self._widgets = widgets
        self._hub = hub

    def add_to(self, actions: ActionRegistry) -> None:
        async def run(item: str = "", how: str = "show") -> dict[str, Any]:
            return self.run(item, how)

        actions.add(NAME, run, "Shows, hides or switches a piece (an item) of a widget made in the widget editor, "
                    "by its name; a name in several layers switches all of them. Gives whether it shows now and "
                    "how many widget pages got it", "Widget item", group="Widgets",
                    options={"item": self.choices, "how": fixed_choices(HOW)},
                    labels={"item": "Item", "how": "What"}, outputs={"shown": "", "pages": "number"})

    async def choices(self) -> dict[str, dict[str, str]]:
        """{widget: {"widget/item": item}} for every editor widget that has pieces."""
        found: dict[str, dict[str, str]] = {}
        for name in self._widgets.names():
            design = self._design(name)
            names = design.item_names() if design else []
            if names:
                found[name] = {f"{name}/{item}": item for item in names}
        return found

    def run(self, item: str, how: str) -> dict[str, Any]:
        widget, _, piece = str(item or "").strip().partition("/")
        if not widget or not piece:
            raise ValueError("pick an item: a widget and the name of one of its pieces")
        design = self._design(widget)
        if design is None:
            raise KeyError(f"there is no widget {widget!r} made in the widget editor")
        if piece not in design.item_names():
            raise KeyError(f"the widget {widget!r} has no piece {piece!r}")
        if how not in HOW:
            raise ValueError(f"what to do: one of {', '.join(HOW)}")
        if how == "switch":
            now = self._hub.item_shown(widget, piece)
            shown = not (not design.starts_hidden(piece) if now is None else now)
        else:
            shown = how == "show"
        return {"shown": shown, "pages": self._hub.show_item(widget, piece, shown)}

    def _design(self, name: str) -> ElementDesign | None:
        widget = self._widgets.get(name)
        return ElementDesign.of(widget) if widget else None
