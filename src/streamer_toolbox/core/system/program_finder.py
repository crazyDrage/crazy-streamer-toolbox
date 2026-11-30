import os
from collections.abc import Callable, Iterable
from pathlib import Path

DEEP = 3  # folders down from an install folder (OBS: obs-studio\bin\64bit\obs64.exe)


class ProgramFinder:
    """Finds a program by its file names (obs64.exe, ...): first among the running ones (when it runs, its path
    is sure), then where Windows says programs are installed (his 11-22: "An auto search would be nice").
    A program kept in a folder of his own (SAMMI, Streamer.bot) is found while it runs, else he picks it."""

    def __init__(self, running: Callable[[], list[Path]], installed: Callable[[], list[Path]]) -> None:
        self._running = running
        self._installed = installed

    def find(self, names: Iterable[str]) -> Path | None:
        wanted = {name.casefold() for name in names}
        if not wanted:
            return None
        found = next((p for p in self._running() if p.name.casefold() in wanted), None)
        if found is not None:
            return found
        for place in self._installed():
            if place.suffix.casefold() == ".exe":
                if place.name.casefold() in wanted and place.is_file():
                    return place
            else:
                found = _look_in(place, wanted, DEEP)
                if found is not None:
                    return found
        return None

    def is_running(self, program: Path) -> bool:
        """By its file name: an OBS started from another copy runs all the same (a second one only warns)."""
        wanted = program.name.casefold()
        return any(p.name.casefold() == wanted for p in self._running())


def _look_in(folder: Path, wanted: set[str], deep: int) -> Path | None:
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return None
    for entry in entries:
        if entry.name.casefold() in wanted and entry.is_file():
            return Path(entry.path)
    if deep > 0:
        for entry in entries:
            if entry.is_dir(follow_symlinks=False):
                found = _look_in(Path(entry.path), wanted, deep - 1)
                if found is not None:
                    return found
    return None
