from collections.abc import Callable

from nicegui import ui

from streamer_toolbox.core.network.network_device import NetworkDevice
from streamer_toolbox.core.network.network_finder import NetworkFinder


class DeviceList:
    """The search for devices in the home network, on the Tools page and in the Find device box's window: a button
    (nothing is searched before it is pressed), a filter, and a row per device with its name, IP and MAC. A second
    search marks what is new since the one before. With on_pick each row has a Choose button; without, the
    addresses are copy buttons."""

    def __init__(self, finder: NetworkFinder, on_pick: Callable[[NetworkDevice], None] | None = None) -> None:
        self._finder = finder
        self._on_pick = on_pick
        self._found: list[NetworkDevice] = []
        self._before: set[str] | None = None  # the MACs of the last search; None: not searched yet
        self._new: set[str] = set()
        self._filter = ""

    def build(self) -> None:
        with ui.row().classes("items-center gap-3 w-full"):
            self._button = ui.button("Search", icon="wifi_find", on_click=self._search).props("no-caps unelevated")
            ui.input(placeholder="Filter by name, IP or MAC", on_change=lambda e: self._filtered(e.value or "")) \
                .props("dense outlined clearable").classes("w-64")
        ui.label("Don't know which one it is? Switch the device off, press Search, switch it on, wait a minute and "
                 "press it again: it is marked as new.").classes("text-xs opacity-60")
        self._rows()

    async def _search(self) -> None:
        self._button.props("loading")
        try:
            devices = await self._finder.devices()
        except Exception as e:
            ui.notify(f"The search didn't work: {e}", type="negative", multi_line=True)
            return
        finally:
            if not self._button.is_deleted:
                self._button.props(remove="loading")
        if self._button.is_deleted:  # the window was closed meanwhile
            return
        macs = {d.mac for d in devices}
        self._new = macs - self._before if self._before is not None else set()
        self._found, self._before = devices, macs
        self._rows.refresh()

    def _filtered(self, text: str) -> None:
        self._filter = text.strip().casefold()
        self._rows.refresh()

    def _shown(self) -> list[NetworkDevice]:
        wanted = {self._filter, self._filter.replace("-", ":")}
        return [d for d in sorted(self._found, key=lambda d: d.mac not in self._new)  # new ones on top
                if any(w in f"{d.name} {d.ip} {d.mac}".casefold() for w in wanted)]

    @ui.refreshable_method
    def _rows(self) -> None:
        if self._before is None:
            return
        count = len(self._found)
        ui.label(f"{count} device{'' if count == 1 else 's'} answered"
                 + (f", {len(self._new)} new since the last search" if self._new else "")).classes("text-sm opacity-80")
        for device in self._shown():
            with ui.row().classes("items-center w-full gap-x-4 gap-y-0 py-1 border-b border-gray-500/20"):
                with ui.row().classes("items-center gap-2 flex-1 min-w-[12rem]"):
                    ui.label(device.name or "(no name)") \
                        .classes("tb-device-name font-medium break-all" + ("" if device.name else " opacity-60"))
                    if device.mac in self._new:
                        ui.badge("new").props("color=positive")
                if self._on_pick is None:
                    self._copied(device.ip, "IP address")
                    self._copied(device.mac, "MAC address")
                else:
                    ui.label(device.ip).classes("tb-device-address font-mono text-xs")
                    ui.label(device.mac).classes("tb-device-address font-mono text-xs opacity-70")
                    ui.button("Choose", on_click=lambda d=device: self._on_pick(d)).props("no-caps outline dense") \
                        .classes("px-2")

    @staticmethod
    def _copied(value: str, what: str) -> None:
        def copy() -> None:
            ui.clipboard.write(value)
            ui.notify(f"{what} copied", type="positive", timeout=1500)

        ui.button(value, icon="content_copy", on_click=copy).props("flat dense no-caps size=sm") \
            .classes("tb-device-address font-mono").tooltip(f"Copy the {what}")
