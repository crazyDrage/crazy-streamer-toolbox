from collections.abc import Callable, MutableMapping
from typing import Any

from nicegui import ui

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.files.box_value_files import BoxValueFiles
from streamer_toolbox.core.interfaces.field_editor import FieldEditor
from streamer_toolbox.core.network.network_device import NetworkDevice
from streamer_toolbox.core.network.network_finder import NetworkFinder
from streamer_toolbox.gui.components.network_tool.device_list import DeviceList


class DeviceInput(FieldEditor):
    """The Find device box's device: its name and a button that opens a window with the search (his 12-21: "a button
    to set MAC/IP ... It will only search after pushing a search button"). Choosing one keeps it in the box and
    fills in the box's IP and MAC address, also over what was typed there (a wire stays)."""

    def __init__(self, label: str, value: Any, actions: ActionRegistry, files: BoxValueFiles,
                 on_change: Callable[[Any], None], params: MutableMapping[str, Any] | None = None) -> None:
        self._label = label or "Device"
        self._value = value
        self._on_change = on_change
        self._params = params if params is not None else {}

    def build(self) -> None:
        with ui.column().classes("w-full gap-1"):
            ui.label(self._label).classes("text-sm font-semibold")
            ui.label(self._now()).classes("text-xs opacity-70")
            ui.button("Choose device", icon="wifi_find", on_click=self._open).props("no-caps outline dense") \
                .classes("px-2").tooltip("Opens a window to search your network; fills in IP and MAC address")

    @staticmethod
    def text(value: Any) -> str:
        return str(value.get("name") or value.get("ip") or "") if isinstance(value, dict) else str(value or "")

    def _now(self) -> str:
        if not isinstance(self._value, dict):
            return "None chosen yet. Or type its MAC address below"
        if self._params.get("mac") != self._value.get("mac"):
            return "The MAC address below was changed by hand"
        return self.text(self._value)

    def _open(self) -> None:
        with ui.dialog() as dialog, ui.card().classes("w-[44rem] max-w-full gap-2"):
            with ui.row().classes("items-center no-wrap w-full"):
                ui.label("Choose a device in your network").classes("text-lg font-semibold flex-1 min-w-0")
                ui.button(icon="close", on_click=dialog.close).props("flat round dense").tooltip("Close")

            def pick(device: NetworkDevice) -> None:
                dialog.close()
                self.choose(device)

            DeviceList(NetworkFinder(), pick).build()
        dialog.on("hide", dialog.delete)
        dialog.open()

    def choose(self, device: NetworkDevice) -> None:
        for field in ("ip", "mac"):  # a field that has something isn't filled in (RegisteredAction.filled)
            if not str(self._params.get(field) or "").startswith("${"):
                self._params[field] = ""
        self._on_change({"name": device.name, "ip": device.ip, "mac": device.mac})
