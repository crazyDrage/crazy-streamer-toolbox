import asyncio
import logging
import sys
import time
from typing import Any

from nicegui import ui

from streamer_toolbox.connections.heartrate.bleak_strap import BleakStrap, none_found
from streamer_toolbox.connections.heartrate.heart_rate import HeartRate
from streamer_toolbox.connections.heartrate.heart_rate_packet import HeartRatePacket
from streamer_toolbox.core.connections.connection_base import ConnectionBase
from streamer_toolbox.core.connections import connection_kinds
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.connections.connection_status import ConnectionStatus
from streamer_toolbox.core.connections.setting_field import SettingField
from streamer_toolbox.core.interfaces.heart_rate_strap import HeartRateStrap

SCAN = 20.0  # seconds it looks for the strap each time
log = logging.getLogger(__name__)
POWER_SAVING = {  # his 12-27: the strap kept getting lost; the PC's Bluetooth adapter was allowed to sleep
    "win32": "Keeps getting lost? Windows may switch the Bluetooth adapter off to save power: Device Manager → "
             "Bluetooth → your adapter → Power Management → untick \"Allow the computer to turn off this device to "
             "save power\".",
    "linux": "Keeps getting lost? USB power saving may switch a USB Bluetooth adapter off: turn off USB autosuspend "
             "for it (e.g. the kernel option usbcore.autosuspend=-1, or TLP's USB_DENYLIST).",
}


class BluetoothHeartRateConnection(ConnectionBase):
    """A heart rate chest strap (or watch) straight over Bluetooth, no app or account in between: his Coospo
    H808S (2026-12-02, from the script stream-stuff wrote and handed over). Its heart rate becomes the heart rate
    (HeartRate: the `heartrate` event, the Get heart rate box), like Pulsoid's and HypeRate's.

    Looks for a device with the Heart Rate Service whose name contains the tab's text, connects and listens; when
    it goes away (taken off) it looks again every few seconds, by itself. Beats without skin contact are left
    out. Off until switched on."""

    id = "bluetooth_heart_rate"
    title = "Heart rate (Bluetooth)"
    icon = "bluetooth"
    kind = connection_kinds.HEART_RATE

    def __init__(self, settings: dict[str, Any], heart: HeartRate, strap: HeartRateStrap | None = None,
                 retry_delay: float = 5.0, scan: float = SCAN) -> None:
        super().__init__({"name": ""}, settings)
        self._heart = heart
        self._strap = strap or BleakStrap()
        self._retry_delay = retry_delay
        self._scan = scan
        self._task: asyncio.Task | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._device = ""
        self._last = ""
        self._since = 0.0  # monotonic time it connected, 0 while not connected
        self._logged = ""  # the last "not found" / error reason written to the log (no repeat every 25 s)

    def fields(self) -> list[SettingField]:
        return [SettingField("name", "Its name contains", hint="e.g. 808 for a Coospo H808S; empty: the first "
                                                               "heart rate strap found")]

    def add_gui_settings(self) -> None:
        ui.label("Wear the strap (it only switches on with skin contact; wet the electrodes a bit). It can be "
                 "connected to one thing at a time: close its phone app first. Bluetooth has to be on on this "
                 "PC.").classes("text-sm opacity-80")
        ui.label("Taken off, the toolbox looks for it again by itself. What comes in: the heart rate. Flows: the "
                 "trigger \"Heart rate changed\" and the box Get heart rate.").classes("text-xs opacity-60")
        hint = POWER_SAVING.get(sys.platform)
        if hint:
            ui.label(hint).classes("text-xs opacity-60")

    async def start(self) -> None:
        await self.stop()
        self._loop = asyncio.get_running_loop()
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
        self._set_status(ConnectionStatus(ConnectionState.OFF))

    async def test(self, settings: dict[str, Any]) -> ConnectionStatus:
        if self._status.ok:  # a connected strap doesn't show itself to a new search
            return self._status
        part = str(settings.get("name") or "")
        try:
            name = await self._strap.find(part, self._scan)
        except Exception as e:  # Bluetooth off, no adapter, bleak missing
            return ConnectionStatus(ConnectionState.ERROR, self._why(e))
        if name is None:
            return ConnectionStatus(ConnectionState.ERROR, none_found(part))
        return ConnectionStatus(ConnectionState.CONNECTED, "", (("Strap", name),))

    async def _run(self) -> None:
        while True:
            self._device, self._last = "", ""
            self._set_status(ConnectionStatus(ConnectionState.CONNECTING, "looking for the strap"))
            try:
                await self._strap.listen(str(self._settings["name"]), self._scan, self._found, self._from_strap)
                why = "the strap went away (taken off? keeps happening: see the power saving tip on this tab)"
                cause = "disconnected"
            except Exception as e:
                why = self._why(e)
                cause = f"{type(e).__name__}: {e}"
            self._log_loss(cause)
            self._set_status(ConnectionStatus(ConnectionState.ERROR,
                                              f"{why}; looking again in {self._retry_delay:.0f} s"))
            await asyncio.sleep(self._retry_delay)

    def _found(self, name: str) -> None:
        self._device = name
        self._since = time.monotonic()
        self._logged = ""
        log.info("connected to %s", name)
        self._show("waiting for the first beat")

    def _log_loss(self, cause: str) -> None:
        """Into the log when a connected strap is lost (how long it was connected, the last thing it told) or
        why it can't be reached (once, not again every round until it changes), so a drop can be looked into."""
        if self._since:
            log.warning("%s lost after %.0f s connected (last: %s): %s", self._device, time.monotonic() - self._since,
                        self._last or "nothing", cause)
            self._since = 0.0
        elif cause != self._logged:
            log.info("strap not reached: %s", cause)
        self._logged = cause

    def _from_strap(self, data: bytes) -> None:
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._packet, data)

    def _packet(self, data: bytes) -> None:
        try:
            bpm, contact = HeartRatePacket.read(data)
        except ValueError:
            return
        if contact is False:
            self._show("no skin contact")
            return
        self._heart.beat(bpm, self.id)
        self._show(f"{bpm} bpm")

    def _show(self, last: str) -> None:
        if last != self._last or not self._status.ok:
            self._last = last
            self._set_status(ConnectionStatus(ConnectionState.CONNECTED, "", (("Strap", self._device),
                                                                              ("Heart rate", last))))

    @staticmethod
    def _why(error: Exception) -> str:
        if isinstance(error, LookupError):
            return str(error)
        if isinstance(error, ModuleNotFoundError):
            return "bleak (the Bluetooth library) is missing: pip install -r requirements.txt"
        return f"Bluetooth: {error or type(error).__name__}"
