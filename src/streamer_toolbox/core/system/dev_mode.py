from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter

TABLE = "dev"  # toolbox.toml: [dev] enabled = true
WORD = "vex.hex"  # typed on Settings → About (outside a text field): the Dev mode window opens


class DevMode:
    """His 11-24 easter egg: "vex.hex" typed on the About page opens a window that switches dev mode on; while
    it is on, Settings has a Dev part (install a version that isn't released, from a file). Kept in this
    toolbox's own settings file, so it is on only in the toolbox folder it was switched on in."""

    def __init__(self, on: bool, writer: ConfigTableWriter) -> None:
        self.on = on
        self._writer = writer

    def set(self, on: bool) -> None:
        self.on = on
        self._writer.save(TABLE, {"enabled": on})
