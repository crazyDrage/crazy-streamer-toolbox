import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

QUERY_LIMITED = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION: also allowed for most programs run as admin
MOST = 4096             # process ids asked for at once (a PC has a few hundred)


class RunningPrograms:
    """The programs running on this PC, each by its full path (his 11-22: "Is there a way to find the open
    software?"). Windows: asks Windows for each process's file, no package needed; Linux: /proc. A process it
    may not look into (a system one) is left out."""

    def paths(self) -> list[Path]:
        return [path for _, path in self.processes()]

    def processes(self) -> list[tuple[int, Path]]:
        """(process id, its file) of each: Close program needs the id."""
        if sys.platform == "win32":
            return _windows()
        if sys.platform.startswith("linux"):
            return _linux()
        return []


def _windows() -> list[tuple[int, Path]]:
    psapi = ctypes.WinDLL("psapi")
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                     ctypes.POINTER(wintypes.DWORD)]
    ids = (wintypes.DWORD * MOST)()
    used = wintypes.DWORD()
    if not psapi.EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(used)):
        return []
    found: list[tuple[int, Path]] = []
    for pid in ids[:used.value // ctypes.sizeof(wintypes.DWORD)]:
        handle = kernel32.OpenProcess(QUERY_LIMITED, False, pid)
        if not handle:
            continue
        try:
            text = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(text))
            if kernel32.QueryFullProcessImageNameW(handle, 0, text, ctypes.byref(size)):
                found.append((int(pid), Path(text.value)))
        finally:
            kernel32.CloseHandle(handle)
    return found


def _linux() -> list[tuple[int, Path]]:
    found: list[tuple[int, Path]] = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                found.append((int(entry.name), (entry / "exe").readlink()))
            except OSError:
                pass
    return found
