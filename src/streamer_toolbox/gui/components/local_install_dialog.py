from collections.abc import Callable

from nicegui import app, ui

from streamer_toolbox.core.app_version import version_numbers
from streamer_toolbox.gui.components.path_browser import PathBrowser
from streamer_toolbox.plugins.local_plugin_installer import LocalPluginInstaller
from streamer_toolbox.plugins.plugin_manifest import MANIFEST, PluginManifest

LAST_PATH = "local_plugin_path"  # app.storage.general: the folder he installed from last, for the next test


class LocalInstallDialog:
    """Plugins → Install from a folder (his wish of 12-26: "a local install for testing ... for offline plugins,
    too"): the plugin's folder or zip is typed or pasted, Look says which plugin it is, and if one with the same
    id is installed it asks to replace it (saying both versions) before anything is copied. `done` gets
    "Installed Shelly 0.2.1 from a folder" for the restart line."""

    def __init__(self, local: LocalPluginInstaller, done: Callable[[str], None]) -> None:
        self._local = local
        self._done = done

    def open(self, path: str = "") -> None:
        with ui.dialog() as dialog, ui.card().classes("w-[34rem] max-w-full gap-3"):
            ui.label("Install a plugin from this PC").classes("text-lg font-semibold")
            ui.label("A plugin folder (the one with plugin.json in it) or a plugin's .zip. It is copied into the "
                     "plugins folder; your folder stays as it is. For testing your own plugin, or a PC without "
                     "internet.").classes("text-sm")
            field = ui.input("Plugin folder or zip", value=path or app.storage.general.get(LAST_PATH, ""),
                             placeholder="C:\\...\\my_plugin").props("outlined dense clearable").classes("w-full")
            about = ui.column().classes("gap-1 w-full")
            said = ui.label("").classes("text-sm text-negative break-words")
            found: dict[str, PluginManifest] = {}

            def look() -> None:
                said.set_text("")
                about.clear()
                found.clear()
                button.set_visibility(False)
                try:
                    manifest = self._local.look(field.value or "")
                except RuntimeError as e:
                    said.set_text(f"Not a plugin: {e}")
                    return
                found["it"] = manifest
                have = self._local.installed().get(manifest.id)
                with about:
                    ui.label(f"{manifest.name} {manifest.version}").classes("font-semibold")
                    by = f" · by {manifest.author}" if manifest.author else ""
                    ui.label(f"{manifest.id}{by}").classes("text-xs opacity-70 font-mono")
                    if manifest.description:
                        ui.label(manifest.description).classes("text-sm break-words")
                    if have is not None:
                        ui.label(f"{manifest.name} is installed already ({have}). Replace it with "
                                 f"{self._which(manifest.version, have)} from this folder?") \
                            .classes("text-sm text-warning font-medium")
                        ui.label(f"Your {have} is kept in the settings folder's cache/plugins/kept; its settings "
                                 "and keys stay.").classes("text-xs opacity-70")
                    ui.label("A plugin is code: once it runs it can do everything the toolbox can. Install only "
                             "what you made or trust.").classes("text-xs opacity-70")
                button.set_text("Replace" if have is not None else "Install")
                button.props(f"icon={'swap_horiz' if have is not None else 'download'}")
                button.set_visibility(True)

            async def install() -> None:
                manifest = found.get("it")
                if manifest is None:
                    return
                button.disable()
                try:
                    installed = await self._local.install(field.value or "")
                except RuntimeError as e:
                    said.set_text(f"Not installed: {e}")
                    button.enable()
                    return
                app.storage.general[LAST_PATH] = str(field.value or "").strip().strip('"')
                dialog.close()
                self._done(f"Installed {installed.name} {installed.version} from this PC")

            async def browse() -> None:
                picked = await PathBrowser("Pick the plugin's folder or zip", (".zip",),
                                           lambda folder: (folder / MANIFEST).is_file(), "plugin").pick(field.value)
                if picked:
                    field.value = picked
                    look()

            with field.add_slot("append"):
                ui.button(icon="folder_open", on_click=browse).props("flat round dense").tooltip("Pick it")
            field.on("keydown.enter", look)
            field.on_value_change(lambda: (about.clear(), found.clear(), button.set_visibility(False)))
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=dialog.close).props("flat no-caps")
                ui.button("Look", icon="search", on_click=look).props("outline no-caps")
                button = ui.button("Install", icon="download", on_click=install).props("unelevated no-caps")
                button.set_visibility(False)  # once Look found a plugin
        dialog.open()
        if field.value:
            look()

    @staticmethod
    def _which(new: str, have: str) -> str:
        if version_numbers(new) > version_numbers(have):
            return f"the newer {new}"
        if version_numbers(new) < version_numbers(have):
            return f"the older {new}"
        return f"its {new}"
