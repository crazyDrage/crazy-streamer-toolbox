import asyncio
from typing import Any

from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.system.connection_programs import ConnectionPrograms


class StartProgram(Box):
    name = "start_program"
    label = "Start connection's program"
    help = "Starts the program of a connection (OBS, VTube Studio, Streamer.bot, ...): the path added on its tab " \
           "under Connections (Add program path). Not again when it already runs. Doesn't wait for it: the flow " \
           "goes on at once"
    group = "Programs"
    hints = {"program": "Which connection's program"}
    outputs = {"started": "yes/no", "path": "text"}

    def __init__(self, programs: ConnectionPrograms) -> None:
        self._programs = programs
        self.options = {"program": self._choices}

    async def _choices(self) -> dict[str, str]:
        return self._programs.choices()

    async def run(self, program: str) -> dict[str, Any]:
        started, path = await asyncio.to_thread(self._programs.start, program)
        return {"started": started, "path": str(path)}
