import asyncio
import shutil
from pathlib import Path

from streamer_toolbox.plugins.plugin_installer import LARGEST_UNPACKED, MOST_FILES, PluginInstaller
from streamer_toolbox.plugins.plugin_manifest import MANIFEST, PluginManifest

SOURCE = ".installed_from"  # in an installed plugin's folder: the folder or zip it came from
SKIPPED = ("__pycache__", ".git", ".idea", ".venv", "*.pyc")


class LocalPluginInstaller:
    """Installs a plugin from this PC instead of a listing (his wish of 12-26: "a local install for testing ...
    for offline plugins, too"): a plugin folder (plugin.json in it, or in its one sub folder), or a plugin's zip
    (a release download, for a PC without internet). It is copied into the plugins folder, so the folder he
    picked stays as it is; a plugin with the same id is kept in cache/plugins/kept first (PluginInstaller.place).
    Where it came from is written next to it (SOURCE), for "Again from its folder" after a change."""

    def __init__(self, installer: PluginInstaller, plugins: Path, work: Path) -> None:
        self._installer = installer
        self._plugins = plugins
        self._work = work

    def look(self, path: str | Path) -> PluginManifest:
        """What the folder or zip holds; raises RuntimeError when it isn't a plugin."""
        source = self._path(path)
        unpacked = self._work / "local.look"
        try:
            if source.is_dir():
                return PluginManifest.read(self._manifest_in(source))
            return PluginManifest.read(PluginInstaller.unpack(source, unpacked, "the zip"))
        except (OSError, ValueError) as e:
            raise RuntimeError(str(e)) from None
        finally:
            shutil.rmtree(unpacked, ignore_errors=True)

    async def install(self, path: str | Path) -> PluginManifest:
        return await asyncio.to_thread(self._install, self._path(path))

    def installed(self) -> dict[str, str]:
        return self._installer.installed()

    def source(self, plugin_id: str) -> str:
        """The folder or zip the installed plugin came from; "" when it came from a listing."""
        try:
            return (self._plugins / plugin_id / SOURCE).read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    def _install(self, source: Path) -> PluginManifest:
        self._work.mkdir(parents=True, exist_ok=True)
        ready = self._work / "local.ready"
        shutil.rmtree(ready, ignore_errors=True)
        unpacked = self._work / "local.unpacked"
        try:
            if source.is_dir():
                folder = self._manifest_in(source).parent
                self._check_size(folder)
                shutil.copytree(folder, ready, ignore=shutil.ignore_patterns(*SKIPPED))
            else:
                shutil.move(str(PluginInstaller.unpack(source, unpacked, "the zip").parent), str(ready))
            manifest = PluginManifest.read(ready / MANIFEST)
            (ready / SOURCE).write_text(str(source), encoding="utf-8")
            target = self._installer.place(ready, manifest.id)
            return PluginManifest.read(target / MANIFEST)
        except (OSError, ValueError) as e:
            raise RuntimeError(str(e)) from None
        finally:
            shutil.rmtree(ready, ignore_errors=True)
            shutil.rmtree(unpacked, ignore_errors=True)

    def _path(self, path: str | Path) -> Path:
        text = str(path).strip().strip('"').strip()
        if not text:
            raise RuntimeError("type or paste the plugin's folder (or its zip)")
        source = Path(text).expanduser()
        if not source.exists():
            raise RuntimeError(f"there is no folder or file {source}")
        if source.is_file() and source.suffix.lower() != ".zip":
            raise RuntimeError("pick the plugin's folder or its .zip")
        try:
            inside = source.resolve().is_relative_to(self._plugins.resolve())
        except OSError:
            inside = False
        if inside:
            raise RuntimeError("that is in the toolbox's plugins folder already: pick the folder you work in")
        return source

    @staticmethod
    def _manifest_in(folder: Path) -> Path:
        if (folder / MANIFEST).is_file():
            return folder / MANIFEST
        found = sorted(folder.glob(f"*/{MANIFEST}"))
        if len(found) == 1:
            return found[0]
        if found:
            names = ", ".join(file.parent.name for file in found)
            raise RuntimeError(f"that folder has several plugins ({names}): pick one of them")
        raise RuntimeError(f"there is no {MANIFEST} in that folder: it isn't a plugin")

    @staticmethod
    def _check_size(folder: Path) -> None:
        count = size = 0
        for file in folder.rglob("*"):
            if any(part in ("__pycache__", ".git", ".venv") for part in file.relative_to(folder).parts):
                continue
            if file.is_file():
                count += 1
                size += file.stat().st_size
                if count > MOST_FILES or size > LARGEST_UNPACKED:
                    raise RuntimeError("that folder has more than 200 MB or 10000 files: not a plugin")
