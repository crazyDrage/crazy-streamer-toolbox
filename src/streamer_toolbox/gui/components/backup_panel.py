import time

from nicegui import run, ui

from streamer_toolbox.core.system.settings_backup import SettingsBackup

SHOWN = 5  # newest backups listed under the button


class BackupPanel:
    """Settings → General → Backup (his 12-08: "we need a `backup settings` button in the settings. I a worried I
    fuck something up with moving things around"): a zip of the settings folder right now, the same one the
    starter makes (SettingsBackup), kept in backups/manual/ so the starter's daily clean-up never takes it."""

    def __init__(self, backup: SettingsBackup) -> None:
        self._backup = backup

    def build(self) -> None:
        ui.label("Backup").classes("text-lg font-semibold")
        ui.label("A copy of all your settings right now: flows, variables, alerts, widgets, Live buttons, "
                 "connections. Make one before you move things around.").classes("text-sm opacity-80")
        button = ui.button("Back up settings now", icon="backup").props("unelevated no-caps")
        button.on_click(lambda: self._make(button))
        self._list()

    async def _make(self, button: ui.button) -> None:
        button.props("loading")
        try:
            made = await run.io_bound(self._backup.make)
        except OSError as e:
            ui.notify(f"The backup failed: {e}", type="negative", multi_line=True)
        else:
            ui.notify(f"Backed up: {made.name}", type="positive")
            self._list.refresh()
        finally:
            button.props(remove="loading")

    @ui.refreshable_method
    def _list(self) -> None:
        zips = self._backup.all()
        if not zips:
            ui.label("No backup made here yet.").classes("text-xs opacity-60")
            return
        with ui.column().classes("gap-0"):
            for zipped in zips[:SHOWN]:
                made = time.strftime("%Y-%m-%d %H:%M", time.localtime(zipped.stat().st_mtime))
                size = zipped.stat().st_size / 1_000_000
                ui.label(f"{made} · {size:.1f} MB").classes("text-xs font-mono")
        ui.label(f"In {self._backup.folder}. To go back: close the toolbox and unpack a zip over the settings "
                 "folder.").classes("text-xs opacity-60 break-words")
