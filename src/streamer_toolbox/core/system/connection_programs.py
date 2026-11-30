from collections.abc import Callable
from pathlib import Path
from typing import Any

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.interfaces.connection import Connection
from streamer_toolbox.core.system.detached_start import start_detached
from streamer_toolbox.core.system.program_finder import ProgramFinder

TABLE = "programs"  # toolbox.toml: [programs] obs = "C:\\Program Files\\obs-studio\\bin\\64bit\\obs64.exe"


class ConnectionPrograms:
    """The program behind each connection (OBS, VTube Studio, Streamer.bot, ...) and starting it (his 11-22: "a
    flow box which is starting the software, and get set a path of the software in the connection. An auto
    search would be nice"). The path is set on the connection's tab, and only there is it ever looked for: when
    he presses Add program path or Find (his 11-22: "We don't search the software to every connection
    automatically ... I don't want look into the private files of the user just because we can"). Starting
    never waits (his answer: "Always just start") and nothing starts by itself ("only by box/button")."""

    def __init__(self, connections: Callable[[], list[Connection]], saved: dict[str, Any],
                 writer: ConfigTableWriter, finder: ProgramFinder,
                 launch: Callable[[Path], None] = start_detached) -> None:
        self._connections = connections
        self._paths = {key: str(value) for key, value in saved.items() if isinstance(value, str)}
        self._writer = writer
        self._finder = finder
        self._launch = launch

    def choices(self) -> dict[str, str]:
        """Connection id → its title, for each connection with a program."""
        return {c.id: c.title for c in self._connections() if c.program}

    def path(self, connection_id: str) -> str:
        """The path he set; "" = none."""
        return self._paths.get(connection_id, "")

    def set_path(self, connection_id: str, path: str) -> None:
        path = path.strip().strip('"')
        self._paths[connection_id] = path
        self._writer.save(TABLE, {connection_id: path})

    def find(self, connection_id: str) -> Path | None:
        """Looks for its program now (running ones first); doesn't keep it. Only when he pressed for it."""
        return self._finder.find(self._connection(connection_id).program)

    def title_and_names(self, connection_id: str) -> tuple[str, tuple[str, ...]]:
        """Its title and its program's file names: the known ones and the one of the path he set (Close program
        finds it by them, no path needed)."""
        connection = self._connection(connection_id)
        path = self.path(connection_id)
        return connection.title, connection.program + ((Path(path).name,) if path else ())

    def is_running(self, connection_id: str) -> bool:
        path = self.path(connection_id)
        return bool(path) and self._finder.is_running(Path(path))

    def start(self, connection_id: str) -> tuple[bool, Path]:
        """(started, its path): not started when it already runs. Raises with words for him when no path is
        set (never looked for here), or the file isn't there."""
        connection = self._connection(connection_id)
        path = self.path(connection_id)
        if not path:
            raise FileNotFoundError(f"{connection.title}: no program path yet. Add it on its tab under Connections "
                                    "(Add program path)")
        program = Path(path)
        if not program.is_file():
            raise FileNotFoundError(f"{connection.title}: there is no program at {program} (moved or uninstalled?). "
                                    "Set it again on its tab under Connections")
        if self._finder.is_running(program):
            return False, program
        self._launch(program)
        return True, program

    def _connection(self, connection_id: str) -> Connection:
        found = next((c for c in self._connections() if c.id == connection_id and c.program), None)
        if found is None:
            raise ValueError(f"no connection with a program is called {connection_id!r}")
        return found
