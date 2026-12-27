import json
from collections.abc import Callable
from typing import Any

from streamer_toolbox.core.interfaces.helper_process import HelperProcess
from streamer_toolbox.core.interfaces.monitor_finder import MonitorFinder
from streamer_toolbox.core.screen.monitor import Monitor
from streamer_toolbox.core.screen.screen_window_setting import ScreenWindowSetting

KEY_PRESSED = "key.pressed"  # the Keyboard connection's event: {key}


class ScreenWindow:
    """The widget in a see-through window over one monitor (his 12-27). The window is a helper program
    (streamer_toolbox.screen_window); every change sends it the whole state as one JSON line: url, rect (real
    pixels), alpha 26-255, click_through, hide_from_capture, fit (the canvas width to stretch, 0 = as it is) and
    shown.

    The hotkeys change only this run: show/hide, and click-through off for a moment (to scroll the chat)."""

    def __init__(self, setting: ScreenWindowSetting, monitors: MonitorFinder, helper: HelperProcess,
                 address: Callable[[str], str], canvas_width: Callable[[str], int | None],
                 widgets: Callable[[], list[str]], on_save: Callable[[], None] = lambda: None) -> None:
        """address(widget) is its page; canvas_width(widget) its width, None when there is no such widget;
        on_save() keeps the settings (ScreenWindows keeps all of them in one file)."""
        self._on_save = on_save
        self._monitors = monitors
        self._helper = helper
        self._address = address
        self._canvas_width = canvas_width
        self._widgets = widgets
        self._setting = setting.checked()
        self._shown = True
        self._click_off = False  # the hotkey switched click-through off for now
        self._visible_now: int | None = None  # the box Screen window set how much it shows, for this run
        self._learning = ""  # "key_show" / "key_click": the next key pressed becomes that hotkey

    def setting(self) -> ScreenWindowSetting:
        return self._setting

    def widgets(self) -> list[str]:
        return self._widgets()

    def monitors(self) -> list[Monitor]:
        return self._monitors.monitors()

    def is_open(self) -> bool:
        return self._helper.running()

    def shown(self) -> bool:
        return self._shown

    def click_through(self) -> bool:
        return self._setting.click_through and not self._click_off

    def save(self, setting: ScreenWindowSetting) -> None:
        """Kept, and the open window changes at once."""
        self._setting = setting.checked()
        self._on_save()
        if self.is_open():
            self._send()

    def open(self) -> str:
        """Opens it; returns why it can't ("" when it opened)."""
        why = self.why_not()
        if why:
            return why
        self._shown = True
        self._click_off = False
        self._visible_now = None
        self._helper.start()
        return "" if self._send() else "the window program didn't start: see the log"

    def why_not(self) -> str:
        if not self._setting.widget:
            return "pick a widget first"
        if self._canvas_width(self._setting.widget) is None:
            return f"there is no widget {self._setting.widget!r} any more"
        if self._monitor() is None:
            return "no monitor found (this works on Windows only)"
        return ""

    def close(self) -> None:
        self._helper.stop()

    def show(self, shown: bool) -> str:
        """The box Screen window: shown opens it when it is closed; hidden hides it (it stays open). Returns why
        it can't ("" when it did)."""
        if not self.is_open():
            return self.open() if shown else ""
        self._shown = shown
        self._send()
        return ""

    def set_visible_now(self, visible: int | None) -> None:
        """How much it shows until it is opened again (10-100 %; None = as its settings say)."""
        self._visible_now = None if visible is None else max(10, min(int(visible), 100))
        if self.is_open():
            self._send()

    def visible(self) -> int:
        return self._setting.visible if self._visible_now is None else self._visible_now

    def toggle_shown(self) -> None:
        if self.is_open():
            self._shown = not self._shown
            self._send()

    def toggle_click_through(self) -> None:
        if self.is_open():
            self._click_off = not self._click_off
            self._send()

    def start(self) -> None:
        """At the toolbox's start: opens it when he asked for that."""
        if self._setting.open_at_start and not self.why_not():
            self.open()

    def learn(self, slot: str) -> None:
        """The next key pressed (not a letter or digit: the toolbox doesn't listen to typing) becomes the hotkey
        in slot, "key_show" or "key_click"; "" stops listening."""
        self._learning = slot if slot in ("key_show", "key_click") else ""

    def learning(self) -> str:
        return self._learning

    def wants_key(self, key: str) -> bool:
        return bool(self._learning) or key in self._setting.keys()

    async def on_event(self, kind: str, data: dict[str, Any]) -> None:
        if kind != KEY_PRESSED:
            return
        key = data.get("key")
        if key and self._learning:
            slot, self._learning = self._learning, ""
            self.save(self._setting.with_(**{slot: key}))
        elif key and key == self._setting.key_show:
            self.toggle_shown()
        elif key and key == self._setting.key_click:
            self.toggle_click_through()

    def state(self) -> dict[str, Any]:
        setting = self._setting
        monitor = self._monitor()
        return {"url": self._address(setting.widget),
                "rect": list(monitor.rect()) if monitor else [0, 0, 800, 600],
                "alpha": round(self.visible() * 255 / 100),
                "click_through": self.click_through(),
                "hide_from_capture": setting.hide_from_capture,
                "fit": (self._canvas_width(setting.widget) or 0) if setting.fit else 0,
                "shown": self._shown}

    def _monitor(self) -> Monitor | None:
        found = self._monitors.monitors()
        picked = next((m for m in found if m.name == self._setting.monitor), None)
        return picked or next((m for m in found if m.primary), found[0] if found else None)

    def _send(self) -> bool:
        return self._helper.send(json.dumps(self.state()))
