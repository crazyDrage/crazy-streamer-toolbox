from urllib.parse import urlparse

from nicegui import ui

from streamer_toolbox.connections.obs.obs_request_error import ObsRequestError
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.gui.components.keep_typed import keep_typed

NOT_FOUND = 600  # obs-websocket's ResourceNotFound


class OverlaySource:
    """Puts an overlay page into OBS as a Browser source: as big as the canvas (a widget with a size of its own:
    that size), its sound through OBS's mixer; gives the Browser sources showing a page a new size. Uses the OBS
    boxes (Create source, Raw request), so it works exactly when they do."""

    def __init__(self, actions: ActionRegistry) -> None:
        self._actions = actions

    async def scenes(self) -> list[str]:
        """OBS's scenes; empty if OBS is off or not there (the scene can still be typed)."""
        try:
            return list(await self._actions.get("obs.create_source").options["scene"]())
        except Exception:
            return []

    async def add(self, scene: str | None, name: str, address: str, size: tuple[int, int] | None = None) -> bool:
        """Makes the Browser source `name` in the scene and says how it went; True if it's there now. When it is
        in OBS already (another scene), that same source goes into this scene too (his round 84: OBS refused a
        second one with that name). size: the page's own (a widget's, his 12-12), else OBS's canvas; one that
        is there already gets it too."""
        if not scene:
            ui.notify("Pick the scene first", type="warning")
            return False
        try:
            kind = await self._kind_of(name)
            if kind is None:
                if size is None:
                    video = await self._actions.run("obs.request", request="GetVideoSettings")
                    size = (video["baseWidth"], video["baseHeight"])
                await self._actions.run("obs.create_source", scene=scene, name=name, kind="browser_source",
                                        settings={"url": address, "width": size[0], "height": size[1],
                                                  "reroute_audio": True})
            elif kind != "browser_source":
                ui.notify(f"OBS has a source called '{name}' already, but it isn't a Browser source ({kind}). "
                          f"Rename that one in OBS, then try again.", type="negative", multi_line=True)
                return False
            elif size is not None and await self._resize(name, size) and await self._in_scene(scene, name):
                ui.notify(f"'{name}' is in {scene} already: it is {size[0]} × {size[1]} now", type="positive")
                return True
            elif await self._in_scene(scene, name):
                ui.notify(f"'{name}' is in {scene} already", type="info")
                return True
            else:
                await self._actions.run("obs.add_source_to_scenes", source=name, places=scene)
                ui.notify(f"'{name}' was in OBS already: it is in {scene} now too (the same source)",
                          type="positive", multi_line=True)
                return True
        except Exception as e:
            ui.notify(str(e), type="negative", multi_line=True)
            return False
        ui.notify(f"'{name}' is in {scene} now", type="positive")
        return True

    async def fit(self, address: str, size: tuple[int, int]) -> list[str] | None:
        """The Browser sources in OBS showing that page get that size (his 12-12: a widget's size is its Browser
        source's); the names of the ones that changed. None: OBS couldn't be asked (off, not connected)."""
        try:
            inputs = (await self._actions.run("obs.request", request="GetInputList",
                                              data={"inputKind": "browser_source"})).get("inputs") or []
            changed = []
            for found in inputs:
                if await self._resize(found["inputName"], size, address):
                    changed.append(found["inputName"])
            return changed
        except Exception:
            return None

    async def move(self, old_address: str, new_address: str, old_name: str, new_name: str) -> list[str] | None:
        """After a page got a new address (a renamed widget): every Browser source in OBS showing the old one
        shows the new one, and the one called old_name is called new_name (when that name is free). The names
        of the sources that changed (their new names). None: OBS couldn't be asked (off, not connected)."""
        try:
            inputs = (await self._actions.run("obs.request", request="GetInputList",
                                              data={"inputKind": "browser_source"})).get("inputs") or []
            names = [found["inputName"] for found in inputs]
            changed = []
            for name in names:
                answer = await self._actions.run("obs.request", request="GetInputSettings",
                                                 data={"inputName": name})
                url = str((answer.get("inputSettings") or {}).get("url") or "")
                if not _same_page(url, old_address):
                    continue
                await self._actions.run("obs.request", request="SetInputSettings", data={
                    "inputName": name, "inputSettings": {"url": _moved(url, new_address)}})
                if name == old_name and new_name not in names:
                    await self._actions.run("obs.request", request="SetInputName",
                                            data={"inputName": name, "newInputName": new_name})
                    name = new_name
                changed.append(name)
            return changed
        except Exception:
            return None

    async def _resize(self, name: str, size: tuple[int, int], address: str | None = None) -> bool:
        """Gives the Browser source that size (only when it shows that address, if one is given); True if it
        changed."""
        answer = await self._actions.run("obs.request", request="GetInputSettings", data={"inputName": name})
        settings = answer.get("inputSettings") or {}
        if address is not None and not _same_page(str(settings.get("url") or ""), address):
            return False
        if (settings.get("width"), settings.get("height")) == size:
            return False
        await self._actions.run("obs.request", request="SetInputSettings", data={
            "inputName": name, "inputSettings": {"width": size[0], "height": size[1]}})
        return True

    async def _kind_of(self, name: str) -> str | None:
        """The kind of OBS's source with that name, None if there is none."""
        try:
            answer = await self._actions.run("obs.request", request="GetInputSettings", data={"inputName": name})
        except ObsRequestError as e:
            if e.code == NOT_FOUND:  # OBS has no source by that name
                return None
            raise
        return answer.get("inputKind")

    async def _in_scene(self, scene: str, name: str) -> bool:
        try:
            await self._actions.run("obs.request", request="GetSceneItemId",
                                    data={"sceneName": scene, "sourceName": name})
        except Exception:
            return False
        return True

    async def ask_and_add(self, name: str, address: str, size: tuple[int, int] | None = None) -> None:
        """A small window that asks for the scene, then adds the source."""
        big = f"{size[0]} × {size[1]}, the widget's size" if size else "as big as your canvas"
        with ui.dialog() as dialog, ui.card().classes("w-96 gap-3"):
            ui.label("Add it to OBS").classes("text-lg font-semibold")
            ui.label(f"Makes the Browser source '{name}' in a scene, {big}.") \
                .classes("text-sm opacity-80")
            scene = keep_typed(ui.select(await self.scenes(), label="Scene", new_value_mode="add-unique")
                               .props("outlined dense options-dense").classes("w-full"))
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
                ui.button("Add", on_click=lambda: dialog.submit(scene.value)).props("unelevated no-caps")
        picked = await dialog
        dialog.delete()
        if picked:
            await self.add(picked, name, address, size)


def _moved(url: str, address: str) -> str:
    """The url with the new address's path; its own host, port and query stay (?a=b, localhost)."""
    return urlparse(url)._replace(path=urlparse(address).path).geturl()


def _same_page(url: str, address: str) -> bool:
    """The same toolbox page: its path and port (127.0.0.1, localhost or the PC's name all reach it)."""
    one, two = urlparse(url), urlparse(address)
    return bool(one.path) and one.path.rstrip("/") == two.path.rstrip("/") and one.port == two.port
