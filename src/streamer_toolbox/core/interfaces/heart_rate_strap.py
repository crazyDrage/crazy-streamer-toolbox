from abc import ABC, abstractmethod
from collections.abc import Callable


class HeartRateStrap(ABC):
    """A Bluetooth heart rate device (chest strap, watch) near this PC: one that advertises the Heart Rate
    Service 0x180D."""

    @abstractmethod
    async def find(self, name_part: str, seconds: float) -> str | None:
        """The name of the first one whose name contains name_part ("" = any), looking at most `seconds`; None:
        none found. Doesn't connect."""

    @abstractmethod
    async def listen(self, name_part: str, seconds: float, found: Callable[[str], None],
                     packet: Callable[[bytes], None]) -> None:
        """Finds one as find() does, connects, says its name to found() and each Heart Rate Measurement it sends
        to packet() (any thread). Returns when it went away. LookupError: none found; other errors: it couldn't
        connect."""
