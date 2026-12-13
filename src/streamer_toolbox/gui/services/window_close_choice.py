import logging
from collections.abc import Callable

from streamer_toolbox.core.system.window_close_setting import ASK, BACKGROUND, WindowCloseSetting

log = logging.getLogger(__name__)


class WindowCloseChoice:
    """What closing the Edge app window does, once it is closed (the fallback for WebviewWindow, which asks
    before: Linux, no WebView2). His 12-13: keep the toolbox running in the background (the tray's Open the
    toolbox brings the window back) or stop it: what Settings → Window says, else asked. Without a question to
    ask (not Windows, no tray icon to come back with) it stops, as before. A window that went because the
    toolbox is stopping anyway asks nothing."""

    def __init__(self, stop: Callable[[], None], stopping: Callable[[], bool],
                 ask: Callable[[], bool] | None = None, setting: WindowCloseSetting | None = None) -> None:
        self._stop = stop
        self._stopping = stopping
        self._ask = ask
        self._setting = setting

    def __call__(self) -> None:
        if self._stopping():
            return
        if self._ask is None:  # no way back to a toolbox in the background: it stops
            self._stop()
            return
        chosen = self._setting.value() if self._setting is not None else ASK
        keep = chosen == BACKGROUND or (chosen == ASK and self._ask())
        if keep:
            log.info("window closed: the toolbox keeps running in the background (tray: Open the toolbox)")
            return
        self._stop()
