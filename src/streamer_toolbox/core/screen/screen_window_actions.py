from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.screen.screen_window import ScreenWindow
from streamer_toolbox.core.screen.screen_windows import ScreenWindows

NAME = "screen.window"
HOW = {"show": "Show it (opens it when closed)", "hide": "Hide it", "switch": "Switch (shown ↔ hidden)",
       "keep": "Leave it as it is"}


class ScreenWindowActions:
    """The box Screen window (his 12-27, his pick 7: flow boxes for the windows of Tools → On my screen): shows,
    hides or switches one window or all, and how much it shows until it is opened again (e.g. a viewer's redeem
    that fades the chat over the game)."""

    def __init__(self, windows: ScreenWindows) -> None:
        self._windows = windows

    def add_to(self, actions: ActionRegistry) -> None:
        async def run(window: str = "", how: str = "show", visible: str = "") -> dict[str, Any]:
            return self.run(window, how, visible)

        actions.add(NAME, run, "Shows, hides or switches a widget window of Tools → On my screen (or all of "
                    "them). How much it shows: 10-100 %, until it is opened again; empty = as its settings say. "
                    "Gives how many windows are shown now", "Screen window", group="Widgets",
                    options={"window": self.choices, "how": fixed_choices(HOW)},
                    labels={"window": "Window", "how": "What", "visible": "How much it shows (%)"},
                    hints={"visible": "empty: leave it"}, outputs={"shown": "number"})

    async def choices(self) -> dict[str, str]:
        found = {"": "All of them"}
        for index, window in enumerate(self._windows.all()):
            found[str(index + 1)] = f"{index + 1}: {window.setting().widget or 'no widget'}"
        return found

    def run(self, window: str, how: str, visible: str) -> dict[str, Any]:
        if how not in HOW:
            raise ValueError(f"what to do: one of {', '.join(HOW)}")
        picked = self._picked(str(window or "").strip())
        amount = self._amount(visible)
        problems = []
        for each in picked:
            if how != "keep":
                shown = (not each.is_open() or not each.shown()) if how == "switch" else how == "show"
                why = each.show(shown)
                if why:
                    problems.append(why)
            if amount is not None:  # after: opening starts as its settings say
                each.set_visible_now(amount)
        if problems and len(problems) == len(picked):
            raise ValueError(f"can't show it: {problems[0]}")
        return {"shown": sum(1 for each in self._windows.all() if each.is_open() and each.shown())}

    def _picked(self, window: str) -> list[ScreenWindow]:
        windows = self._windows.all()
        if not window:
            return windows
        if not window.isdigit() or not 1 <= int(window) <= len(windows):
            raise KeyError(f"there is no screen window {window!r}: Tools → On my screen has {len(windows)}")
        return [windows[int(window) - 1]]

    @staticmethod
    def _amount(visible: Any) -> int | None:
        text = str(visible if visible is not None else "").strip().rstrip("%").strip()
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            raise ValueError(f"how much it shows: a number from 10 to 100, not {visible!r}") from None
