from pathlib import Path

from streamer_toolbox.core.interfaces.system_sounds import SystemSounds


class FakeSystemSounds(SystemSounds):
    """System sounds from a dict: event name → file."""

    def __init__(self, files: dict[str, Path]) -> None:
        self._files = files

    def file(self, event: str) -> Path | None:
        return self._files.get(event)
