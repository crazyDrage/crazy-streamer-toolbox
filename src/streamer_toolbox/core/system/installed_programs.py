import os
import re
import sys
from pathlib import Path

UNINSTALL = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
UNINSTALL_32 = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
APP_PATHS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
STEAM = r"Software\Valve\Steam"
LIBRARY = re.compile(r'"path"\s+"([^"]+)"')  # a line of Steam's libraryfolders.vdf


class InstalledPrograms:
    """Where Windows says programs are installed: App Paths (a program file each), the list of Settings → Apps
    (its folder, its icon, which is often the program itself, and its uninstaller's folder) and the game folders of Steam's libraries
    (VTube Studio, Warudo, VNyan, ...). Files and folders, for ProgramFinder to look through. Elsewhere: none."""

    def places(self) -> list[Path]:
        if sys.platform != "win32":
            return []
        import winreg
        places: list[Path] = []
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for key in _subkeys(winreg, root, APP_PATHS):
                places += _file(_value(winreg, root, key, ""))
            for parent in (UNINSTALL, UNINSTALL_32):
                for key in _subkeys(winreg, root, parent):
                    places += _file(_value(winreg, root, key, "DisplayIcon"))
                    # its uninstaller usually sits in its folder (Lumia Stream gives nothing else)
                    places += [p.parent for p in _file(_value(winreg, root, key, "UninstallString"))]
                    folder = _value(winreg, root, key, "InstallLocation").strip().strip('"')
                    if folder:
                        places.append(Path(folder))
        places += _steam_games(_value(winreg, winreg.HKEY_CURRENT_USER, STEAM, "SteamPath"))
        return places


def _subkeys(winreg, root, parent: str) -> list[str]:
    try:
        with winreg.OpenKey(root, parent) as key:
            return [f"{parent}\\{winreg.EnumKey(key, i)}" for i in range(winreg.QueryInfoKey(key)[0])]
    except OSError:
        return []


def _value(winreg, root, key: str, name: str) -> str:
    try:
        with winreg.OpenKey(root, key) as opened:
            value = winreg.QueryValueEx(opened, name)[0]
    except OSError:
        return ""
    return os.path.expandvars(value) if isinstance(value, str) else ""


def _file(text: str) -> list[Path]:
    """A program file from a registry text: "C:\\x\\obs64.exe",0 → C:\\x\\obs64.exe; not an .exe: none."""
    text = text.strip()
    if text.startswith('"'):
        text = text[1:].split('"', 1)[0]
    else:
        text = re.sub(r",\s*-?\d+$", "", text)
    return [Path(text)] if text.casefold().endswith(".exe") else []


def _steam_games(steam: str) -> list[Path]:
    if not steam:
        return []
    libraries = [Path(steam)]
    try:
        text = (Path(steam) / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8", errors="replace")
        libraries += [Path(path.replace("\\\\", "\\")) for path in LIBRARY.findall(text)]
    except OSError:
        pass
    games: list[Path] = []
    for library in dict.fromkeys(p.resolve() for p in libraries):
        common = library / "steamapps" / "common"
        try:
            games += [entry for entry in common.iterdir() if entry.is_dir()]
        except OSError:
            pass
    return games
