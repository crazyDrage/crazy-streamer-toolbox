from nicegui import ui

from streamer_toolbox.core.screen.screen_window import ScreenWindow
from streamer_toolbox.core.screen.screen_windows import ScreenWindows

KEYS = {"key_show": "Show / hide", "key_click": "Click-through off for a moment"}


class ScreenWindowTool:
    """On my screen, on the Tools page (his 12-27): a widget see-through over one whole monitor, for reading chat
    while a game runs on the same screen. His picks: widget and monitor, fit, see-through level, click-through,
    open at start, hotkeys; and hide from capture. Several of them (his 12-27): "Add monitor" next to the monitor,
    and then a tab per window under the description."""

    def __init__(self, windows: ScreenWindows) -> None:
        self._windows = windows
        self._index = 0

    @property
    def _window(self) -> ScreenWindow:
        windows = self._windows.all()
        self._index = max(0, min(self._index, len(windows) - 1))
        return windows[self._index]

    def build(self) -> None:
        with ui.card().classes("w-full gap-2"):
            ui.label("A widget over your whole monitor").classes("text-lg font-semibold")
            ui.label("Shows a widget see-through on top of everything, e.g. your chat over the game you play. "
                     "Clicks go through it to the game.").classes("text-sm opacity-80")
            self._body()

    @ui.refreshable
    def _body(self) -> None:
        window, setting = self._window, self._window.setting()
        widgets = window.widgets()
        monitors = window.monitors()
        windows = self._windows.all()
        if len(windows) > 1:
            numbers = {m.name: number for number, m in enumerate(monitors, start=1)}
            main = next((m.name for m in monitors if m.primary), "")
            with ui.tabs(value=self._index, on_change=lambda e: self._pick(e.value)).props("dense align=left no-caps") \
                    .classes("w-full"):
                for index, each in enumerate(windows):
                    shown = each.setting()
                    number = numbers.get(shown.monitor or main, "?")
                    ui.tab(index, f"Monitor {number}: {shown.widget or 'no widget'}"
                           + (" ●" if each.is_open() else ""))
        with ui.row().classes("items-center gap-3 w-full"):
            ui.select({name: name for name in widgets}, label="Widget", value=setting.widget or None,
                      on_change=lambda e: self._save(widget=e.value or "")).classes("min-w-56")
            choices = {m.name: m.label(number) for number, m in enumerate(monitors, start=1)}
            picked = setting.monitor if setting.monitor in choices else next(
                (m.name for m in monitors if m.primary), None)
            ui.select(choices, label="Monitor", value=picked,
                      on_change=lambda e: self._save(monitor=e.value or "")).classes("min-w-48")
            ui.button("Add monitor", icon="add", on_click=self._add).props("flat no-caps") \
                .tooltip("Another widget window, e.g. on your other monitor")
            if len(windows) > 1:
                ui.button(icon="delete", on_click=self._remove).props("flat round") \
                    .tooltip("Take this window away (it closes)")
        with ui.row().classes("items-center gap-2 w-full"):
            ui.label("How much it shows").classes("text-sm")
            ui.slider(min=10, max=100, step=5, value=setting.visible) \
                .on("change", lambda e: self._save(visible=int(e.args))).props("label").classes("w-64")
            ui.label(f"{setting.visible} %").classes("text-sm opacity-70")
        ui.switch("Stretch the widget to the monitor's width", value=setting.fit,
                  on_change=lambda e: self._save(fit=e.value)) \
            .tooltip("A widget made for 1920 wide fills a 2560 wide monitor too")
        ui.switch("Clicks go through it", value=setting.click_through,
                  on_change=lambda e: self._save(click_through=e.value)) \
            .tooltip("Off: you can scroll and click in the widget, but not in what is behind it")
        ui.switch("Hide it from screenshots, OBS and screen sharing", value=setting.hide_from_capture,
                  on_change=lambda e: self._save(hide_from_capture=e.value)) \
            .tooltip("You still see it; a capture of this monitor sees what is behind it")
        ui.switch("Open it when the toolbox starts", value=setting.open_at_start,
                  on_change=lambda e: self._save(open_at_start=e.value))
        ui.label("Hotkeys").classes("text-sm font-semibold mt-2")
        for slot, title in KEYS.items():
            with ui.row().classes("items-center gap-2"):
                ui.label(title).classes("text-sm w-56")
                listening = window.learning() == slot
                ui.label("press a key ..." if listening else getattr(setting, slot) or "none") \
                    .classes("text-sm font-mono " + ("text-primary" if listening else "opacity-80"))
                ui.button("Stop" if listening else "Set", on_click=lambda s=slot, on=listening: self._learn(
                    "" if on else s)).props("flat dense no-caps")
                if getattr(setting, slot):
                    ui.button(icon="close", on_click=lambda s=slot: self._save(**{s: ""})) \
                        .props("flat dense round size=sm").tooltip("No hotkey")
        ui.label("Hotkeys need the Keyboard connection switched on. F-keys and shortcuts work; single letters "
                 "don't, the toolbox doesn't listen to typing. The hotkeys change it until it is opened again.") \
            .classes("text-xs opacity-60")
        with ui.row().classes("items-center gap-2 mt-2"):
            if window.is_open():
                ui.button("Close it", icon="close", on_click=self._close).props("no-caps")
                ui.label("Open" + ("" if window.shown() else ", hidden by its hotkey")).classes("text-sm opacity-70")
            else:
                ui.button("Open it", icon="open_in_new", on_click=self._open).props("no-caps color=primary")
        ui.label("Games in exclusive fullscreen draw over every window: use borderless or windowed.") \
            .classes("text-xs opacity-60")
        if window.learning():
            ui.timer(0.5, self._check_learned)

    def _pick(self, index) -> None:
        self._index = int(index)
        self._body.refresh()

    def _add(self) -> None:
        self._index = self._windows.add()
        self._body.refresh()

    def _remove(self) -> None:
        self._windows.remove(self._index)
        self._index = max(0, self._index - 1)
        self._body.refresh()

    def _save(self, **changes) -> None:
        self._window.save(self._window.setting().with_(**changes))
        self._body.refresh()

    def _learn(self, slot: str) -> None:
        self._window.learn(slot)
        self._body.refresh()

    def _check_learned(self) -> None:
        if not self._window.learning():
            self._body.refresh()

    def _open(self) -> None:
        why = self._window.open()
        if why:
            ui.notify(f"Can't open it: {why}", type="warning")
        self._body.refresh()

    def _close(self) -> None:
        self._window.close()
        self._body.refresh()
