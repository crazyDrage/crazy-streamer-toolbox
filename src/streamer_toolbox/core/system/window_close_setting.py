import tomllib
from pathlib import Path

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter

TABLE, KEY = "window", "on_close"
ASK, BACKGROUND, STOP = "ask", "background", "stop"
CHOICES = {ASK: "Ask every time", BACKGROUND: "Keep running in the background", STOP: "Stop the toolbox"}


class WindowCloseSetting:
    """What closing the toolbox's window does (his 12-13): ask, keep the toolbox running in the background (the
    tray icon opens the window again) or stop it. Kept in toolbox.toml as [window] on_close. Read from the file
    each time: the window belongs to the starter, Settings → Window (and the question's Remember) change it."""

    def __init__(self, path: Path, writer: ConfigTableWriter | None = None) -> None:
        self._path = path
        self._writer = writer or ConfigTableWriter(path)

    def value(self) -> str:
        try:
            table = tomllib.loads(self._path.read_text(encoding="utf-8")).get(TABLE, {})
        except (OSError, ValueError):
            return ASK
        found = str(table.get(KEY, ASK) if isinstance(table, dict) else ASK).strip()
        return found if found in CHOICES else ASK

    def choose(self, value: str) -> None:
        if value not in CHOICES:
            raise ValueError(f"not a choice: {value!r}")
        self._writer.save(TABLE, {KEY: value})
