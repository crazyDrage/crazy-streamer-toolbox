import platform

from nicegui import ui
from nicegui.events import KeyEventArguments

from streamer_toolbox.core.app_version import APP_VERSION
from streamer_toolbox.core.system.dev_mode import WORD, DevMode
from streamer_toolbox.core.system.toolbox_update import REPO
from streamer_toolbox.gui.components.outside_link import outside_link


class AboutPanel:
    """Settings → About: the toolbox's name, version and links. It also listens for WORD typed anywhere on the
    page except in a text field (his 11-24 easter egg, "a dev menue"): that opens the Dev mode window. Nothing on
    the page hints at it."""

    def __init__(self, dev: DevMode) -> None:
        self._dev = dev

    def build(self) -> None:
        ui.label("About").classes("text-lg font-semibold")
        ui.label("Crazy Streamer Toolbox").classes("text-base font-semibold")
        ui.label(f"Version {APP_VERSION} · Python {platform.python_version()}").classes("text-sm opacity-80")
        ui.label("Made by crazyDrage, built with Hex.").classes("text-sm")
        with ui.row().classes("items-baseline gap-x-3 gap-y-0 text-sm"):
            outside_link("The toolbox on GitHub", f"https://github.com/{REPO}")
            outside_link("All versions", f"https://github.com/{REPO}/releases")
        typed: list[str] = []

        def key(e: KeyEventArguments) -> None:
            if not e.action.keydown or e.action.repeat:
                return
            name = e.key.name
            if len(name) != 1:
                return
            typed.append(name.casefold())
            del typed[:-len(WORD)]
            if "".join(typed) == WORD:
                typed.clear()
                self._window()

        # input, textarea and select are left out: typing in a field never counts
        ui.keyboard(on_key=key, ignore=["input", "select", "textarea"])

    def _window(self) -> None:
        with ui.dialog() as dialog, ui.card().classes("w-[28rem] max-w-full gap-3"):
            ui.label("Dev mode").classes("text-lg font-semibold")
            ui.label("For testing versions that aren't released yet. While it is on, Settings has a Dev part "
                     "that installs a toolbox file like an update. It is on only in this toolbox folder: use "
                     "it in a copy, not in the toolbox you stream with.").classes("text-sm")
            switch = ui.switch("Dev mode", value=self._dev.on)
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Close", on_click=dialog.close).props("flat no-caps")
                ui.button("Save", on_click=lambda: self._save(switch.value, dialog)).props("unelevated no-caps")
        dialog.open()

    def _save(self, on: bool, dialog: ui.dialog) -> None:
        dialog.close()
        if on == self._dev.on:
            return
        self._dev.set(on)
        # the side menu shows or hides Dev after the page loads again
        ui.navigate.to("/settings?show=dev" if on else "/settings?show=about")
