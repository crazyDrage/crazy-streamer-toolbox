from dataclasses import dataclass


@dataclass(frozen=True)
class Monitor:
    """One monitor as Windows has it: its device name (\\\\.\\DISPLAY2, which stays the same when monitors are
    plugged in in another order) and where it is on the desktop, in real pixels."""

    name: str
    x: int
    y: int
    width: int
    height: int
    primary: bool = False

    def rect(self) -> tuple[int, int, int, int]:
        return self.x, self.y, self.width, self.height

    def label(self, number: int) -> str:
        """"2: 2560 × 1440 (main)" for the monitor list; number counts from 1."""
        return f"{number}: {self.width} × {self.height}" + (" (main)" if self.primary else "")
