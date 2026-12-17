import os
import sys
from pathlib import Path

from streamer_toolbox.core.interfaces.system_sounds import SystemSounds

SCHEME = r"AppEvents\Schemes\Apps\.Default"  # under HKEY_CURRENT_USER: the sound scheme in use


class WindowsSystemSounds(SystemSounds):
    """Reads the file of each event from the user's sound scheme, as Windows plays it (%SystemRoot% and the like
    filled in). Not on Windows: no sounds."""

    def file(self, event: str) -> Path | None:
        if sys.platform != "win32":
            return None
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{SCHEME}\{event}\.Current") as key:
                value = winreg.QueryValue(key, None)
        except OSError:
            return None
        value = os.path.expandvars(str(value or "").strip())
        return Path(value) if value else None
