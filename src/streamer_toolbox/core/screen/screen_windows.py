from collections.abc import Callable
from dataclasses import replace
from typing import Any

from streamer_toolbox.core.screen.screen_window import ScreenWindow
from streamer_toolbox.core.screen.screen_window_setting import ScreenWindowSetting
from streamer_toolbox.core.screen.screen_window_store import ScreenWindowStore

MakeWindow = Callable[[ScreenWindowSetting, Callable[[], None]], ScreenWindow]


class ScreenWindows:
    """Several screen windows (his 12-27: "an option to have multiple of this widget screens"), each a ScreenWindow
    with its own helper program, all kept in one file. There is always at least one."""

    def __init__(self, store: ScreenWindowStore, make: MakeWindow) -> None:
        """make(setting, on_save) builds one window that calls on_save when its settings change."""
        self._store = store
        self._make = make
        self._windows = [make(setting, self._save) for setting in store.load()] or \
            [make(ScreenWindowSetting(), self._save)]

    def all(self) -> list[ScreenWindow]:
        return list(self._windows)

    def add(self) -> int:
        """Another window like the one before it (same widget and look), on the next monitor no window uses yet,
        closed, without hotkeys or opening at start. Returns its index."""
        last = self._windows[-1]
        used = {window.setting().monitor or self._main(last) for window in self._windows}
        free = [monitor.name for monitor in last.monitors() if monitor.name not in used]
        setting = replace(last.setting(), monitor=free[0] if free else last.setting().monitor, open_at_start=False,
                          key_show="", key_click="")
        self._windows.append(self._make(setting, self._save))
        self._save()
        return len(self._windows) - 1

    def remove(self, index: int) -> None:
        """Closes it and forgets it; the last one stays."""
        if len(self._windows) > 1 and 0 <= index < len(self._windows):
            self._windows.pop(index).close()
            self._save()

    def wants_key(self, key: str) -> bool:
        return any(window.wants_key(key) for window in self._windows)

    async def on_event(self, kind: str, data: dict[str, Any]) -> None:
        for window in list(self._windows):
            await window.on_event(kind, data)

    def start(self) -> None:
        for window in self._windows:
            window.start()

    def close(self) -> None:
        for window in self._windows:
            window.close()

    @staticmethod
    def _main(window: ScreenWindow) -> str:
        return next((monitor.name for monitor in window.monitors() if monitor.primary), "")

    def _save(self) -> None:
        self._store.save([window.setting() for window in self._windows])
