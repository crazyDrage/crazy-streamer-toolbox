import ctypes
import os
import signal
import sys
from ctypes import wintypes

WM_CLOSE = 0x0010


def ask_to_close(pid: int) -> bool:
    """Like clicking its X: the program closes itself, may ask first (OBS while streaming) and saves what it
    saves on closing. Windows: WM_CLOSE to each of its open windows (minimized ones too); False when it has none
    (hidden in the tray, or no window at all): nothing was asked. Linux: SIGTERM, what a desktop's "close"
    sends to a program that has no window of its own."""
    if sys.platform != "win32":
        os.kill(pid, signal.SIGTERM)
        return True
    user32 = ctypes.WinDLL("user32")
    windows: list[int] = []
    each = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def look(hwnd: int, _: int) -> bool:
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            windows.append(hwnd)
        return True

    user32.EnumWindows(each(look), 0)
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    for hwnd in windows:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    return bool(windows)


def end_process(pid: int) -> None:
    """Ends it at once, without asking it (Task Manager's End task); what it hasn't saved is lost."""
    os.kill(pid, signal.SIGTERM if sys.platform == "win32" else signal.SIGKILL)  # Windows: TerminateProcess
