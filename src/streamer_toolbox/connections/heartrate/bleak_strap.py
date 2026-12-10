import asyncio
from collections.abc import Callable

from streamer_toolbox.core.interfaces.heart_rate_strap import HeartRateStrap

SERVICE = "0000180d-0000-1000-8000-00805f9b34fb"      # Heart Rate Service
MEASUREMENT = "00002a37-0000-1000-8000-00805f9b34fb"  # Heart Rate Measurement
LOOK = 1.0  # seconds between two looks whether it is still connected


def none_found(name_part: str) -> str:
    named = f" with \"{name_part.strip()}\" in its name" if name_part.strip() else ""
    return f"no heart rate strap{named} found: is it worn (electrodes a bit wet), Bluetooth on, and not " \
           "connected to a phone or another app?"


class BleakStrap(HeartRateStrap):
    """HeartRateStrap over bleak (Windows: WinRT, Linux: BlueZ). bleak is imported only when used, so the
    toolbox starts without it."""

    async def find(self, name_part: str, seconds: float) -> str | None:
        device = await self._device(name_part, seconds)
        return None if device is None else self._name(device)

    async def listen(self, name_part: str, seconds: float, found: Callable[[str], None],
                     packet: Callable[[bytes], None]) -> None:
        from bleak import BleakClient
        device = await self._device(name_part, seconds)
        if device is None:
            raise LookupError(none_found(name_part))
        gone = asyncio.Event()
        loop = asyncio.get_running_loop()
        async with BleakClient(device, disconnected_callback=lambda _c: loop.call_soon_threadsafe(gone.set)) \
                as client:
            found(self._name(device))
            await client.start_notify(MEASUREMENT, lambda _sender, data: packet(bytes(data)))
            while client.is_connected and not gone.is_set():
                try:
                    await asyncio.wait_for(gone.wait(), LOOK)
                except asyncio.TimeoutError:
                    pass

    @staticmethod
    async def _device(name_part: str, seconds: float):
        from bleak import BleakScanner
        part = name_part.strip().lower()

        def fits(device, advertised) -> bool:
            if SERVICE not in [u.lower() for u in advertised.service_uuids]:
                return False
            return part in (device.name or advertised.local_name or "").lower()

        return await BleakScanner.find_device_by_filter(fits, timeout=seconds)

    @staticmethod
    def _name(device) -> str:
        return f"{device.name or 'no name'} ({device.address})"
