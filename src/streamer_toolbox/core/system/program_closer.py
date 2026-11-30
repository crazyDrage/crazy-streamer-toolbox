import os
from collections.abc import Callable, Iterable
from pathlib import Path

from streamer_toolbox.core.system.process_close import ask_to_close, end_process


class ProgramCloser:
    """Closes a running program by its file names (obs64.exe, ...), every copy of it (his 11-22: "can we make a
    flow to close software, too?"). Asked like its X by default; forced only when he says so. Looks only at the
    running programs' list, and only when a box or button asks. The toolbox itself is never closed this way."""

    def __init__(self, processes: Callable[[], list[tuple[int, Path]]],
                 ask: Callable[[int], bool] = ask_to_close, end: Callable[[int], None] = end_process) -> None:
        self._processes = processes
        self._ask = ask
        self._end = end

    def running(self, names: Iterable[str]) -> list[int]:
        """The process ids of the program running now; [] = not running."""
        wanted = {name.casefold() for name in names if name}
        own = {os.getpid(), os.getppid()}
        return [pid for pid, path in self._processes() if path.name.casefold() in wanted and pid not in own]

    def close(self, names: Iterable[str], force: bool) -> tuple[int, int]:
        """(how many were running, how many were asked or ended). Asked: one without an open window (in the
        tray) can't be asked; it is left running and not counted. Gone in between: not counted, no error."""
        ids = self.running(names)
        done = 0
        for pid in ids:
            try:
                if force:
                    self._end(pid)
                    done += 1
                elif self._ask(pid):
                    done += 1
            except ProcessLookupError:  # closed by itself in between
                pass
        return len(ids), done
