import asyncio
import faulthandler
import io
import logging
import time
from pathlib import Path
from typing import IO

log = logging.getLogger(__name__)
NAME = "stop_stacks.txt"


class StopRecorder:
    """His 12-12: "check why the toolbox doesn't stop" (the launcher ended it 45 s after the stop). Writes each step
    of a stop into the log (stop asked, shutdown steps done, ending), and when the toolbox still runs `after`
    seconds after the stop, where it is: every thread's stack (faulthandler, also when the event loop itself is
    stuck) and every task still waiting (when the loop runs), into logs/stop_stacks.txt. Nothing happens
    while the toolbox runs normally."""

    def __init__(self, folder: Path, after: float = 30.0) -> None:
        self._file = folder / NAME
        self._after = after
        self._out: IO[str] | None = None
        self._asked = 0.0

    def stopping(self, loop: asyncio.AbstractEventLoop) -> None:
        """The stop was asked (from any thread)."""
        log.info("stop asked: closing")
        self._asked = time.monotonic()
        self._file.parent.mkdir(parents=True, exist_ok=True)
        self._out = self._file.open("w", encoding="utf-8")
        self._out.write(f"The toolbox still ran {self._after:g} s after it was asked to stop.\n\nThreads:\n")
        self._out.flush()
        faulthandler.dump_traceback_later(self._after, file=self._out)
        loop.call_soon_threadsafe(loop.call_later, self._after, self._tasks)

    def steps_done(self) -> None:
        log.info("stop: shutdown steps done")

    def ended(self) -> None:
        """At the very end (atexit): a stop that got here in time leaves no stacks file; a slow one keeps it."""
        faulthandler.cancel_dump_traceback_later()
        if self._out is not None:
            self._out.close()
            self._out = None
            took = time.monotonic() - self._asked
            if took < self._after:
                self._file.unlink(missing_ok=True)
            log.info("stop: ended %.1f s after it was asked", took)

    def _tasks(self) -> None:
        if self._out is None:
            return
        text = io.StringIO()
        for task in asyncio.all_tasks():
            text.write(f"\n{task!r}\n")
            task.print_stack(limit=8, file=text)
        self._out.write("\nTasks still waiting:\n" + text.getvalue())
        self._out.flush()
        log.warning("still not closed %g s after the stop: where it waits is in %s", self._after, self._file)
