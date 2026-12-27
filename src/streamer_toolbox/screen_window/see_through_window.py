import ctypes
import logging
import threading
import time
from ctypes import wintypes
from typing import Any

log = logging.getLogger(__name__)

GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x80000, 0x20, 0x80, 0x08000000
LWA_ALPHA = 0x2
WDA_NONE, WDA_EXCLUDEFROMCAPTURE = 0, 0x11
HWND_TOPMOST = -1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x1, 0x2, 0x10
SW_HIDE, SW_SHOWNOACTIVATE = 0, 4
DWMWA_SYSTEMBACKDROP_TYPE, BACKDROP_NONE = 38, 1
FIT = ("(() => { const fit = () => { document.documentElement.style.zoom = %d ? innerWidth / %d : ''; };"
       " fit(); window.onresize = fit; })()")


class _Margins(ctypes.Structure):
    _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int), ("top", ctypes.c_int), ("bottom", ctypes.c_int)]


class SeeThroughWindow:
    """The pywebview window made see-through and click-through (tried 12-27, temp/click_thru/try_window.py).
    pywebview's own transparent=True still shows a dark backdrop on Windows 11: the backdrop goes, and the DWM
    frame covers the whole window, so where the page is transparent the desktop shows. apply(state) takes the
    whole state ScreenWindow sends; Windows calls run on the window's own thread."""

    def __init__(self, window: Any) -> None:
        self._window = window
        self._state: dict[str, Any] = {}
        self._ready = threading.Event()
        self._stopped = threading.Event()
        self._user32 = ctypes.windll.user32
        self._user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        self._user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        self._user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        self._user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                              ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        window.events.loaded += self._fit
        window.events.shown += self._shown

    def apply(self, state: dict[str, Any]) -> None:
        url_before = self._state.get("url")
        self._state = state
        if not self._ready.wait(15):
            return
        if url_before and state.get("url") and state["url"] != url_before:
            self._window.load_url(state["url"])  # the fit follows on "loaded"
        self._on_ui(self._styles)
        self._fit()

    def keep_on_top(self) -> None:
        """Every 2 s back on top: a game that also wants to be on top would cover it otherwise."""
        while not self._stopped.wait(2):
            if self._ready.is_set() and self._state.get("shown", True):
                try:
                    self._user32.SetWindowPos(self._hwnd(), HWND_TOPMOST, 0, 0, 0, 0,
                                              SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
                except Exception as e:  # the window is going
                    log.debug("keep on top: %s", e)
                    return

    def stop(self) -> None:
        """Before the window goes: nothing touches it any more."""
        self._stopped.set()

    def _shown(self) -> None:
        threading.Thread(target=self._first, daemon=True).start()

    def _first(self) -> None:
        for _ in range(100):  # the native window comes a moment after "shown"
            if getattr(self._window, "native", None) is not None:
                break
            time.sleep(0.1)
        self._on_ui(self._see_through)
        self._ready.set()
        if self._state:
            self.apply(self._state)

    def _hwnd(self) -> int:
        return self._window.native.Handle.ToInt64()

    def _on_ui(self, work) -> None:
        from System import Action  # pythonnet, there with pywebview on Windows
        self._window.native.Invoke(Action(work))

    def _see_through(self) -> None:
        from System.Drawing import Color
        hwnd = wintypes.HWND(self._hwnd())
        self._window.native.BackColor = Color.Black
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(ctypes.c_int(BACKDROP_NONE)), 4)
        dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(_Margins(-1, -1, -1, -1)))

    def _styles(self) -> None:
        state, hwnd = self._state, self._hwnd()
        ex = self._user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) | WS_EX_LAYERED | WS_EX_TOOLWINDOW
        if state.get("click_through", True):
            ex |= WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
        else:  # he can click and scroll in it until click-through is back on
            ex &= ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
        self._user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)
        self._user32.SetLayeredWindowAttributes(wintypes.HWND(hwnd), 0, int(state.get("alpha", 255)), LWA_ALPHA)
        self._user32.SetWindowDisplayAffinity(
            wintypes.HWND(hwnd), WDA_EXCLUDEFROMCAPTURE if state.get("hide_from_capture") else WDA_NONE)
        if state.get("shown", True):
            x, y, width, height = state.get("rect", (0, 0, 800, 600))
            self._user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            self._user32.SetWindowPos(hwnd, HWND_TOPMOST, x, y, width, height, SWP_NOACTIVATE)
        else:
            self._user32.ShowWindow(hwnd, SW_HIDE)

    def _fit(self) -> None:
        if not self._ready.is_set():
            return
        width = int(self._state.get("fit") or 0)
        try:
            self._window.evaluate_js(FIT % (width, width or 1))
        except Exception as e:  # the page may be loading again
            log.debug("fit: %s", e)
