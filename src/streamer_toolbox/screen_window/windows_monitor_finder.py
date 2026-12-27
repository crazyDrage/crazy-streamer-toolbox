import ctypes
import sys
from ctypes import wintypes

from streamer_toolbox.core.interfaces.monitor_finder import MonitorFinder
from streamer_toolbox.core.screen.monitor import Monitor

PER_MONITOR_AWARE_V2 = -4  # DPI_AWARENESS_CONTEXT: real pixels, whatever the Windows scaling


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


class WindowsMonitorFinder(MonitorFinder):
    """Windows' monitor list in real pixels (the asking thread is made DPI aware only for the call, so the rest of
    the toolbox is left as it was)."""

    def monitors(self) -> list[Monitor]:
        if sys.platform != "win32":
            return []
        user32 = ctypes.windll.user32
        found: list[Monitor] = []

        def each(handle, _dc, _rect, _data) -> bool:
            info = _MonitorInfo()
            info.cbSize = ctypes.sizeof(_MonitorInfo)
            if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
                r = info.rcMonitor
                found.append(Monitor(info.szDevice, r.left, r.top, r.right - r.left, r.bottom - r.top,
                                     bool(info.dwFlags & 1)))
            return True

        callback = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                                      ctypes.POINTER(wintypes.RECT), ctypes.c_void_p)(each)
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        before = user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(PER_MONITOR_AWARE_V2))
        try:
            user32.EnumDisplayMonitors(None, None, callback, 0)
        finally:
            if before:
                user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(before))
        return sorted(found, key=lambda m: (not m.primary, m.x, m.y))
