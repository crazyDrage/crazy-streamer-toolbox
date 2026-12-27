import json

from nicegui import ui

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_use import BUTTON, FLOW, TEMPLATE, FlowUse
from streamer_toolbox.core.flows.flow_uses import FlowUses

GROUPS = {FLOW: ("Flows with a box of it", "account_tree"), BUTTON: ("Live buttons", "grid_view"),
          TEMPLATE: ("Flow templates", "bookmarks")}

KINDS = {FLOW: "Flow", BUTTON: "Live button", TEMPLATE: "Template"}


class FlowUsesWindow:
    """The window that shows where a flow is used (FlowUses), from the flow editor and the Flows page's menus.
    A click opens that place in a window of its own, so what isn't saved in the editor stays."""

    def __init__(self, uses: FlowUses) -> None:
        self._uses = uses

    def summary(self, name: str) -> str:
        """The editor's button: "Used in 3 places"."""
        count = len(self._uses.of(name))
        return "Not used elsewhere" if not count else "Used in 1 place" if count == 1 else f"Used in {count} places"

    def left_behind(self, flows: list[Flow]) -> list[str]:
        """What still uses these flows when they are deleted, a line each, for the delete question (his 12-21)."""
        names = frozenset(f.name for f in flows)
        lines = []
        for flow in flows:
            for use in self._uses.of(flow.name, names):
                which = f" → {flow.label}" if len(flows) > 1 else ""
                lines.append(f"{KINDS[use.kind]} {use.title}{which} ({'switched off · ' if use.off else ''}{use.where})")
        return lines

    def open(self, name: str, label: str) -> None:
        uses = self._uses.of(name)
        with ui.dialog() as dialog, ui.card().classes("w-[34rem] max-w-full gap-2"):
            with ui.row().classes("items-center no-wrap w-full"):
                ui.label(f"Where {label} is used").classes("text-lg font-semibold flex-1 min-w-0")
                ui.button(icon="close", on_click=dialog.close).props("flat round dense").tooltip("Close")
            if not uses:
                ui.label("No other flow, Live button or template uses it.").classes("text-sm")
            for kind, (title, icon) in GROUPS.items():
                found = [use for use in uses if use.kind == kind]
                if found:
                    ui.label(f"{title} ({len(found)})").classes("text-xs font-semibold uppercase tracking-wider "
                                                               "text-primary pt-2")
                    with ui.list().props("dense").classes("w-full"):
                        for use in found:
                            self._row(use, icon)
            ui.label(f"SAMMI, Kit and other programs start it by its name flow.{name}: the toolbox can't see "
                     "that here.").classes("text-xs opacity-60 pt-2")
        dialog.on("hide", dialog.delete)
        dialog.open()

    @staticmethod
    def _row(use: FlowUse, icon: str) -> None:
        # runs in the browser: a new window is only allowed straight from the click
        with ui.item().props("clickable").on("click", js_handler=f"() => tbNewWindow({json.dumps(use.address)})") \
                .tooltip("Open it in a new window"):
            with ui.item_section().props("avatar").classes("min-w-0 pr-3"):
                ui.icon(icon).classes("opacity-40" if use.off else "text-primary")
            with ui.item_section():
                ui.item_label(use.title)
                ui.item_label(("Switched off · " if use.off else "") + use.where).props("caption")
            with ui.item_section().props("side"):
                ui.icon("open_in_new").classes("text-base")
