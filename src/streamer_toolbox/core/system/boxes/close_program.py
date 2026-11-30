import asyncio
from typing import Any

from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.system.connection_programs import ConnectionPrograms
from streamer_toolbox.core.system.program_closer import ProgramCloser

LOOK = 0.5  # seconds between two looks whether it is gone


class CloseProgram(Box):
    """His 11-22: "can we make a flow to close software, too?". Start program's other half."""

    name = "close_program"
    label = "Close program"
    help = "Closes the program of a connection (OBS, VTube Studio, Streamer.bot, ...) like clicking its X: it may " \
           "ask first (OBS while streaming) and saves what it saves on closing. Force ends it at once instead. " \
           "Then waits until it is gone. Not running: goes on at once"
    group = "Programs"
    labels = {"force": "Force", "seconds": "Wait until gone (seconds)"}
    hints = {"program": "Which connection's program",
             "force": "Off: like its X. On: like Task Manager's End task: nothing is asked, what isn't saved is "
                      "lost. Needed for a program hidden in the tray (it has no window to ask)",
             "seconds": "The longest it waits until the program is gone, e.g. 10. 0 = doesn't wait"}
    outputs = {"was_running": "yes/no", "closed": "yes/no"}

    def __init__(self, programs: ConnectionPrograms, closer: ProgramCloser, look: float = LOOK) -> None:
        self._programs = programs
        self._closer = closer
        self._look = look
        self.options = {"program": self._choices}

    async def _choices(self) -> dict[str, str]:
        return self._programs.choices()

    async def run(self, program: str, force: bool = False, seconds: float = 10.0) -> dict[str, Any]:
        title, names = self._programs.title_and_names(program)
        try:
            running, done = await asyncio.to_thread(self._closer.close, names, bool(force))
        except PermissionError:
            raise PermissionError(f"Windows didn't let the toolbox close {title} (started as administrator?)") \
                from None
        if not running:
            return {"was_running": False, "closed": True}
        if not done and not force:
            raise ValueError(f"{title} runs but has no open window to close (hidden in the tray?). Switch on Force "
                             "to end it")
        loop = asyncio.get_running_loop()
        end = loop.time() + max(0.0, float(seconds or 0))
        while True:
            gone = not await asyncio.to_thread(self._closer.running, names)
            if gone or loop.time() >= end:
                return {"was_running": True, "closed": gone}
            await asyncio.sleep(self._look)
