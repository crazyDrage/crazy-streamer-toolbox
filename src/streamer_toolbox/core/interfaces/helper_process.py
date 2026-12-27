from abc import ABC, abstractmethod


class HelperProcess(ABC):
    """A small program the toolbox starts beside itself and tells things line by line (the screen window). It
    ends when the toolbox does: its input closes."""

    @abstractmethod
    def start(self) -> None:
        """Starts it if it isn't running."""

    @abstractmethod
    def send(self, line: str) -> bool:
        """One line to it; False when it isn't running (any more)."""

    @abstractmethod
    def running(self) -> bool:
        """True while it runs."""

    @abstractmethod
    def stop(self) -> None:
        """Ends it; nothing when it isn't running."""
