from nicegui import ui

from streamer_toolbox.core.actions.registered_action import CATEGORY_TITLES
from streamer_toolbox.core.events.common_events import SAME
from streamer_toolbox.gui.components.flow_editor.trigger_kinds import TRIGGER_KINDS

PLATFORMS = {"youtube": "YouTube", "rumble": "Rumble", "fansly": "Fansly", "streamsocket": "StreamSocket"}
NAMES = {"twitch.cheer": "Bits (cheer)", "twitch.power_up": "Power-up or Bits combo",
         "streamsocket.event": "Extension event (bits)"}  # where the event's own name says too little


def sources(kind: str) -> list[tuple[str, str]]:
    """The connections whose event starts an Any platform start box, (connection, its event), in the order
    CommonEvents lists them: "paid_redeem" → [("Twitch", "Power-up or Bits combo"), ...]."""
    found = []
    for source, same in SAME.items():
        if same != kind:
            continue
        platform = source.partition(".")[0]
        title = PLATFORMS.get(platform) or CATEGORY_TITLES.get(platform) or platform.title()
        name = NAMES.get(source) or TRIGGER_KINDS.get(source, ("", source))[1]
        if name.casefold().startswith(title.casefold() + " "):  # "YouTube new member" → "new member"
            name = name[len(title) + 1:]
        found.append((title, name[:1].upper() + name[1:]))
    return found


class CommonEventSources:
    """The info button of an Any platform start box (his round 106: "it needs an info button that will show a
    popup ... which connection triggers the start box, and which event triggers it ... a table/list and easy to
    read without a lot of text")."""

    @staticmethod
    def button(kind: str, title: str) -> None:
        found = sources(kind)
        if not found:
            return

        def show() -> None:
            with ui.dialog() as dialog, ui.card().classes("gap-2 min-w-72"):
                ui.label(title).classes("text-base font-semibold")
                ui.table(columns=[{"name": "connection", "label": "Connection", "field": "connection",
                                   "align": "left"},
                                  {"name": "event", "label": "Its event", "field": "event", "align": "left"}],
                         rows=[{"connection": c, "event": e} for c, e in found], row_key="connection") \
                    .props("flat dense hide-bottom").classes("w-full")
                ui.label("Other connections don't have this event.").classes("text-xs opacity-60")
                ui.button("Close", on_click=dialog.close).props("flat no-caps").classes("self-end")
            dialog.open()

        ui.button(icon="info", on_click=show).props("flat round dense size=sm") \
            .tooltip("Which connections start it")
