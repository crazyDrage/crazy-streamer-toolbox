from abc import ABC, abstractmethod

from streamer_toolbox.core.screen.monitor import Monitor


class MonitorFinder(ABC):
    """The monitors on this PC, main one first."""

    @abstractmethod
    def monitors(self) -> list[Monitor]:
        """Empty where they can't be asked (not Windows)."""
