import sys
from pathlib import Path

STEAM_ID = "665300"  # Stream Avatars on Steam
DATA = Path("LocalLow") / "ClonzeWork" / "Streaming Avatars" / "data"  # Unity: <company>/<product>


class StreamAvatarsFolder:
    """Where Stream Avatars keeps its scripts. Not next to the program: Unity programs keep their data in
    AppData\\LocalLow\\<company>\\<product> (his: ...\\ClonzeWork\\Streaming Avatars\\data\\scripts). His 12-22: "we don't
    need the script folder. We have the program path", so there is no field for it.

    On Windows that's the same for everyone. On Linux Stream Avatars runs through Steam's Proton, whose Windows
    folders are in <steamapps>/compatdata/665300/pfx: found from the program path set on the tab (…/steamapps/
    common/Stream Avatars/StreamAvatars.exe). The Linux way is worked out from how Proton lays out its folders, not
    tried on a real Linux."""

    def __init__(self, home: Path | None = None, platform: str = sys.platform) -> None:
        self._home = home or Path.home()
        self._platform = platform

    def scripts(self, program_path: str = "") -> Path | None:
        """The scripts folder, or None when it can't be known (Linux without a program path under steamapps)."""
        if self._platform == "win32":
            return self._home / "AppData" / DATA / "scripts"
        steamapps = next((folder for folder in Path(program_path).parents if folder.name == "steamapps"), None) \
            if program_path.strip() else None
        if steamapps is None:
            return None
        return steamapps / "compatdata" / STEAM_ID / "pfx" / "drive_c" / "users" / "steamuser" / "AppData" / DATA \
            / "scripts"
