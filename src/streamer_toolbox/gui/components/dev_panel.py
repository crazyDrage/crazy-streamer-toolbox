from pathlib import Path

from nicegui import ui

from streamer_toolbox.core.app_version import APP_VERSION
from streamer_toolbox.core.system.dev_mode import DevMode
from streamer_toolbox.core.system.toolbox_restart import ToolboxRestart
from streamer_toolbox.core.system.toolbox_update import ToolboxUpdate
from streamer_toolbox.gui.components.file_dialog import FileDialog

ENDINGS = (".zip", ".gz", ".tgz")  # the file window looks at the last ending only (.tar.gz → .gz)


class DevPanel:
    """Settings → Dev, only in dev mode (DevMode, his 11-24): install a toolbox from a file on this PC, a version
    that isn't released yet (built with devtools/package, or a GitHub run's download). It goes like an update
    (ToolboxUpdate.prepare_file): the settings into backups/, then the toolbox stops, swaps itself and starts
    again. His plan: copy the toolbox folder, switch dev mode on in the copy and install there, so his stream
    toolbox stays as it is."""

    def __init__(self, dev: DevMode, update: ToolboxUpdate, restart: ToolboxRestart, folder: Path) -> None:
        self._dev = dev
        self._update = update
        self._restart = restart
        self._folder = folder  # this toolbox's folder (the one the new version goes into)

    def build(self) -> None:
        ui.label("Dev").classes("text-lg font-semibold")
        ui.label(f"Dev mode is on in this toolbox ({self._folder}).").classes("text-sm break-all")
        ui.label("Install a version from a file").classes("text-base font-semibold mt-2")
        ui.label(f"This is {APP_VERSION}. Pick a toolbox download (.zip, or .tar.gz on Linux): it goes in like "
                 "an update, also when it is older or not released. A copy of the settings goes into the backups "
                 "folder first.").classes("text-sm opacity-80")
        if not self._update.installable:
            ui.label("This toolbox runs from its code (it has a .git folder or no python folder), so it can't "
                     "install a file. Use a downloaded toolbox, or a copy of one.").classes("text-sm text-warning")
        elif not self._restart.available:
            ui.label("This toolbox wasn't started by its start program, so it can't swap itself. Start it with "
                     "start.bat or crazy-streamer-toolbox.exe.").classes("text-sm text-warning")
        else:
            ui.button("Pick a file", icon="folder_open", on_click=self._pick).props("outline no-caps")
        ui.button("Switch dev mode off", icon="code_off", on_click=self._off).props("flat no-caps").classes("mt-2")

    async def _pick(self) -> None:
        picked = await FileDialog(ENDINGS).open()
        if not picked:
            return
        file = Path(picked)
        with ui.dialog() as dialog, ui.card().classes("w-[32rem] max-w-full gap-3"):
            ui.label("Install this file?").classes("text-lg font-semibold")
            ui.label(str(file)).classes("text-sm font-mono break-all")
            ui.label(f"It replaces {APP_VERSION} in {self._folder}. The settings stay; a copy goes into the "
                     "backups folder first. Then the toolbox stops and comes back by itself.").classes("text-sm")
            said = ui.label("").classes("text-sm whitespace-pre-line")
            spinner = ui.spinner(size="sm")
            spinner.visible = False

            async def install() -> None:
                button.disable()
                spinner.visible = True
                said.set_text("Unpacking ...")
                try:
                    version = await self._update.prepare_file(file)
                except Exception as e:
                    said.set_text(f"Not installed: {e}")
                    said.classes(add="text-negative")
                    spinner.visible = False
                    button.enable()
                    return
                said.set_text(f"Installing {version}: the toolbox stops now and comes back by itself.")
                ui.timer(0.5, lambda: self._restart.request(update=True), once=True)

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=dialog.close).props("flat no-caps")
                button = ui.button("Install", icon="system_update", on_click=install) \
                    .props("unelevated no-caps color=warning")
        dialog.open()

    def _off(self) -> None:
        self._dev.set(False)
        ui.navigate.to("/settings?show=about")
