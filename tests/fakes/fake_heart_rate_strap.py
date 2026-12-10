import asyncio
from collections.abc import Callable

from streamer_toolbox.core.interfaces.heart_rate_strap import HeartRateStrap


class FakeHeartRateStrap(HeartRateStrap):
    """A strap that is there (name) or not (None). While listened to, send() hands it packets from another
    thread's point of view and take_off() ends the connection."""

    def __init__(self, name: str | None = "Coospo H808S (AA:BB)") -> None:
        self.name = name
        self.asked: list[str] = []
        self.listens = 0
        self._packet: Callable[[bytes], None] | None = None
        self._gone = asyncio.Event()

    async def find(self, name_part: str, seconds: float) -> str | None:
        self.asked.append(name_part)
        return self.name if self.name and name_part.lower() in self.name.lower() else None

    async def listen(self, name_part: str, seconds: float, found: Callable[[str], None],
                     packet: Callable[[bytes], None]) -> None:
        self.listens += 1
        name = await self.find(name_part, seconds)
        if name is None:
            raise LookupError("no heart rate strap found")
        self._gone = asyncio.Event()
        self._packet = packet
        found(name)
        await self._gone.wait()
        self._packet = None

    def send(self, data: bytes) -> None:
        assert self._packet is not None, "not listened to"
        self._packet(data)

    def take_off(self) -> None:
        self._gone.set()
