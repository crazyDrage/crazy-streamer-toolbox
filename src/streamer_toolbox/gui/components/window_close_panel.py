from nicegui import ui

from streamer_toolbox.core.system.window_close_setting import CHOICES, WindowCloseSetting


class WindowClosePanel:
    """Settings → Window (his 12-13): what closing the toolbox's window does. The window's question has a
    Remember tick that sets it too."""

    def __init__(self, setting: WindowCloseSetting) -> None:
        self._setting = setting

    def build(self) -> None:
        ui.label("Window").classes("text-lg font-semibold")
        ui.label("What closing the toolbox's window does. In the background, flows, alerts, overlays, SAMMI and the "
                 "Live page on your phone keep working; the toolbox icon next to the clock opens the window "
                 "again.").classes("text-sm opacity-80")
        ui.select(CHOICES, value=self._setting.value(), label="When the window is closed",
                  on_change=lambda e: self._choose(e.value)).props("outlined dense").classes("w-full max-w-md")
        ui.label("Counts at once. Only for the toolbox's own window (start.bat): a browser tab closes alone, and "
                 "the toolbox keeps running.").classes("text-xs opacity-60")

    def _choose(self, value: str) -> None:
        self._setting.choose(value)
        ui.notify(f"Closing the window: {CHOICES[value].lower()}", type="positive")
