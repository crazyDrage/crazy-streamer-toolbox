from typing import TYPE_CHECKING

from nicegui import ui

if TYPE_CHECKING:
    from streamer_toolbox.connections.streamavatars_connection import StreamAvatarsConnection


class StreamAvatarsSetupGuide:
    """Stream Avatars' Step by step (his 12-22: "making the file alone is too less. We need to make a popup to connect
    it, where we go step by step. a copy name for the command name would be nice, too"): a window over the tab from
    switching the connection on to Stream Avatars using the toolbox's points. Steps that the toolbox can see show
    a live tick: the connection is on, the script is written, the script is connected."""

    def __init__(self, connection: "StreamAvatarsConnection") -> None:
        self._connection = connection

    def open(self) -> None:
        with ui.dialog().props("maximized") as dialog, ui.card().classes("w-full items-center"):
            with ui.column().classes("w-full max-w-[52rem] gap-2"):
                with ui.row().classes("items-center w-full no-wrap"):
                    ui.label("Stream Avatars, step by step").classes("text-xl font-semibold")
                    ui.space()
                    ui.button(icon="close", on_click=dialog.close).props("flat round").tooltip("Close")
                ui.label("At the end, Stream Avatars' shop, duels and payouts use the toolbox's points. Best done "
                         "while you're not live.").classes("text-sm opacity-80")
                with ui.stepper().props("vertical header-nav animated").classes("w-full") as stepper:
                    self._steps(stepper, dialog)
        dialog.on("hide", dialog.delete)
        dialog.open()

    def _steps(self, stepper: ui.stepper, dialog: ui.dialog) -> None:
        connection = self._connection
        name = connection.script_name
        with ui.step("on", title="1. Switch the connection on", icon="toggle_on"):
            self._text("On the tab behind this window: the switch On at the top. It lets Stream Avatars' script in.")
            self._check(lambda: connection.settings["enabled"], "The connection is on.",
                        "The connection is off: switch it on, on the tab.")
            self._next(stepper)
        with ui.step("script", title="2. Write the script", icon="note_add"):
            self._text(f"The toolbox makes the folder {name} with the script in Stream Avatars' scripts folder "
                       "(the same files Stream Avatars' Create Script makes).")
            ui.button("Write script into the folder", icon="note_add", on_click=connection.write_script) \
                .props("no-caps unelevated")
            self._check(connection.script_written, "The script is in the folder.", "No script written yet.")
            self._next(stepper)
        with ui.step("command", title="3. Make the command in Stream Avatars", icon="terminal"):
            self._list(["Stream Avatars → Bot Commands → Edit Custom Commands.",
                        "Make a new command with this name (it must be the same as the script's folder):"])
            with ui.row().classes("items-center gap-2 pl-4"):
                ui.label(name).classes("font-mono text-base px-2 py-1 rounded bg-black/30")
                ui.button("Copy name", icon="content_copy", on_click=lambda: self._copy_name(name)) \
                    .props("no-caps outline dense")
            self._list(["Open its settings (the option button → Edit) and switch Advanced on: without it there is "
                        "no Run as.",
                        'Run as: "On Connect". Restriction doesn\'t matter for On Connect.',
                        "Press Create Script: that links the command to the script (the toolbox's files stay as "
                        "they are). Without it the command runs nothing.",
                        "Save."])
            self._next(stepper)
        with ui.step("connect", title="4. Connect Stream Avatars again", icon="link"):
            self._text("Disconnect and connect Stream Avatars (or restart it) after the command is saved: an On "
                       "Connect script starts only when Stream Avatars connects. The script then connects to the "
                       "toolbox.")
            self._check(connection.is_connected, "Stream Avatars' script is connected to the toolbox.",
                        "Waiting for the script's hello…")
            self._text("Nothing after a minute? Check that the command's name is exactly the folder's name, Advanced "
                       "is on, Run as is On Connect and Create Script was pressed. The toolbox may be started before "
                       "or after Stream Avatars: the script asks again every 10 s.", faint=True)
            self._next(stepper)
        with ui.step("points", title="5. Use the toolbox's points", icon="toll"):
            self._list(["First, if your viewers' points are in Mix It Up: Tools → Points → Move the amounts over "
                        "from Mix It Up.",
                        "Stream Avatars → Shop Editing → Currency Settings: choose the Lua script (LuaScript).",
                        "In the same place, switch Stream Avatars' own payout off (or 0), or viewers earn twice: the "
                        "toolbox gives out the points (Tools → Points).",
                        "Try it: look at a viewer's balance in Stream Avatars, buy something, and see the number "
                        "change on the Points page."])
            with ui.row().classes("gap-2"):
                ui.button("Back", on_click=stepper.previous).props("flat no-caps")
                ui.button("Done", icon="check", on_click=dialog.close).props("unelevated no-caps")

    @staticmethod
    def _check(test, yes: str, no: str) -> None:
        """A line that follows what the toolbox sees, every second."""
        with ui.row().classes("items-center gap-2"):
            icon = ui.icon("hourglass_empty")
            label = ui.label().classes("text-sm font-medium")

        def show() -> None:
            done = bool(test())
            icon.name, icon.props["color"] = ("check_circle", "positive") if done else ("hourglass_empty", "warning")
            icon.update()
            label.text = yes if done else no

        show()
        ui.timer(1.0, show)

    @staticmethod
    def _copy_name(name: str) -> None:
        ui.clipboard.write(name)
        ui.notify(f"Copied: {name}", type="positive")

    @staticmethod
    def _next(stepper: ui.stepper) -> None:
        with ui.row().classes("gap-2"):
            ui.button("Back", on_click=stepper.previous).props("flat no-caps")
            ui.button("Next", on_click=stepper.next).props("unelevated no-caps")

    @staticmethod
    def _text(text: str, faint: bool = False) -> None:
        ui.label(text).classes("text-sm" + (" opacity-60" if faint else ""))

    @staticmethod
    def _list(lines: list[str]) -> None:
        for line in lines:
            with ui.row().classes("no-wrap gap-2 items-start"):
                ui.label("•").classes("text-sm")
                ui.label(line).classes("text-sm")
