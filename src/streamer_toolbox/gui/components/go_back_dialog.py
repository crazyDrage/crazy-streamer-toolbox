import re
from pathlib import Path

from nicegui import ui

from streamer_toolbox.core.app_version import APP_VERSION, stage
from streamer_toolbox.core.system.toolbox_restart import ToolboxRestart
from streamer_toolbox.core.system.toolbox_update import REPO, ToolboxUpdate
from streamer_toolbox.gui.components.outside_link import outside_link

STAMP = re.compile(r"^before-(.+)-(\d{4}-\d{2}-\d{2})_(\d{2})-(\d{2})-\d{2}\.zip$")


def backup_label(backup: Path) -> str:
    """before-0.7.0-2026-12-13_01-20-05.zip → "Before 0.7.0 (2026-12-13 01:20)"."""
    found = STAMP.match(backup.name)
    return f"Before {found[1]} ({found[2]} {found[3]}:{found[4]})" if found else backup.name


class GoBackDialog:
    """Settings → General → Go back to an older version (his 12-11: "going a version back should be possible
    for every future event ... We need a simple version to restore the old version and settings if something
    went wrong"). Picks an older release and, if he wants, the settings copy from before an update; the toolbox
    copies the settings as they are now, stops, puts the copy back and the older version in, and starts again."""

    def __init__(self, update: ToolboxUpdate, restart: ToolboxRestart) -> None:
        self._update = update
        self._restart = restart

    async def open(self) -> None:
        with ui.dialog() as dialog, ui.card().classes("w-[36rem] max-w-full gap-3"):
            ui.label("Go back to an older version").classes("text-lg font-semibold")
            ui.label(f"This is {APP_VERSION}. For when something doesn't work since an update.") \
                .classes("text-sm opacity-80")
            if not (self._update.installable and self._restart.available):
                ui.label("This toolbox runs from its code: switch to an older version with git, or get one from "
                         "its page.").classes("text-sm")
                outside_link("All versions", f"https://github.com/{REPO}/releases")
                with ui.row().classes("w-full justify-end"):
                    ui.button("Close", on_click=dialog.close).props("flat no-caps")
                dialog.open()
                return
            loading = ui.label("Asking GitHub for the older versions ...").classes("text-sm opacity-80")
            body = ui.column().classes("w-full gap-3")
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=dialog.close).props("flat no-caps")
                go = ui.button("Download and go back", icon="history").props("unelevated no-caps")
                go.disable()
        dialog.open()
        try:
            releases = await self._update.older()
        except Exception as e:
            loading.set_text(f"Couldn't ask GitHub: {e}")
            loading.classes(replace="text-sm text-negative")
            return
        if not releases:
            loading.set_text("There is no older version to go back to.")
            return
        loading.set_visibility(False)
        backups = self._update.backups()
        with body:
            version = ui.select({r.version: r.version + ("" if stage(r.version) == "release" else
                                                         f" ({stage(r.version)}, a test version)")
                                 for r in releases}, value=releases[0].version, label="Version") \
                .props("outlined dense").classes("w-64 max-w-full")
            put_back = ui.checkbox("Also put back my settings from before an update", value=bool(backups)) \
                .props("dense")
            copy = ui.select({str(b): backup_label(b) for b in backups}, value=str(backups[0]) if backups else None,
                             label="Settings copy").props("outlined dense").classes("w-full") \
                .bind_visibility_from(put_back, "value")
            if not backups:
                put_back.disable()
                ui.label("There is no copy from before an update in the backups folder: your settings stay as "
                         "they are.").classes("text-xs opacity-60")
            ui.label("First your settings as they are now are copied into the backups folder, so you can come "
                     "back to them. With a copy put back, what it holds goes back to how it was then; things "
                     "made since stay. Without one, your settings stay as they are: the older version leaves "
                     "alone what it doesn't know yet. Then the toolbox stops, puts the older version in and "
                     "starts again by itself (a minute or two).").classes("text-sm")
            said = ui.label("").classes("text-sm whitespace-pre-line")

        async def go_back() -> None:
            release = next(r for r in releases if r.version == version.value)
            restore = Path(copy.value) if put_back.value and copy.value else None
            go.disable()
            said.set_text(f"Downloading {release.version} ...")
            try:
                await self._update.prepare(release, restore)
            except Exception as e:
                said.set_text(f"Not done: {e}")
                said.classes(replace="text-sm text-negative whitespace-pre-line")
                go.enable()
                return
            said.set_text("Going back: the toolbox stops now and comes back by itself.")
            ui.timer(0.5, lambda: self._restart.request(update=True), once=True)

        go.on_click(go_back)
        go.enable()
