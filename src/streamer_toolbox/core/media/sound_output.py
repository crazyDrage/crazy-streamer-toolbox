from typing import Any

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter

TABLE, KEY = "sound", "output"


class SoundOutput:
    """His 12-12: "a default audio output device in the settings. On Windows, some softwares change it around
    without asking". The output the toolbox's sounds play on, by its name (an output's id changes between starts),
    kept in toolbox.toml as [sound] output. Empty = the system's default, which follows Windows' choice."""

    def __init__(self, table: dict[str, Any], writer: ConfigTableWriter) -> None:
        self._name = str(table.get(KEY, "") or "").strip()
        self._writer = writer

    @property
    def name(self) -> str:
        return self._name

    def choose(self, name: str) -> None:
        self._name = str(name or "").strip()
        self._writer.save(TABLE, {KEY: self._name})
