from abc import ABC, abstractmethod
from pathlib import Path


class SystemSounds(ABC):
    """The sounds the operating system plays for its own events (Windows: Control Panel → Sound → Sounds)."""

    @abstractmethod
    def file(self, event: str) -> Path | None:
        """The sound file set for an event (Windows' name, e.g. SystemExclamation); None when none is set."""
