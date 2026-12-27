from nicegui import ui

from streamer_toolbox.connections.keyboard.browser_key import BrowserKey
from streamer_toolbox.connections.keyboard.key_groups import KEY_GROUPS, group_of
from streamer_toolbox.connections.keyboard.key_name import ORDER, KeyName

MODIFIER_TITLES = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}
GROUP_NOTES = {
    "Letters": "A letter alone also fires every time you type it: tick Ctrl, Alt or Win with it.",
    "Numbers": "A number alone also fires every time you type it: tick Ctrl, Alt or Win with it.",
    "Numpad": "The number pad's own keys (Num Lock on), not the numbers above the letters. Alone they also fire "
              "while you type numbers on the pad.",
    "Mouse": "Left and right fire on every click, in every window (e.g. for a mouse overlay).",
}
# the next key pressed on the page goes to the element as a "tbkey" event; the page itself doesn't act on it
LISTEN = """(() => {
    const target = getHtmlElement(%d);
    const once = (e) => {
        if (["Control", "Shift", "Alt", "Meta", "AltGraph"].includes(e.key)) return;
        e.preventDefault();
        e.stopPropagation();
        window.removeEventListener("keydown", once, true);
        target.dispatchEvent(new CustomEvent("tbkey", {detail: {
            code: e.code, key: e.key, ctrl: e.ctrlKey, alt: e.altKey, shift: e.shiftKey, win: e.metaKey}}));
    };
    window.addEventListener("keydown", once, true);
})()"""


class KeyDialog:
    """The window that picks the key of a Key trigger: tick Ctrl / Alt / Shift / Win, then a group (his 12-22:
    "categories like letter, numbers, F keys, numpad, media, mouse") and a key in it; or "Press the key" and then
    the key itself (with what is held down). The page only listens for one key after that button, so typing
    elsewhere is never read. A key no group has (vk173) can still be typed under Its name."""

    def __init__(self, current: str) -> None:
        self._held, self._base = KeyName.parts(current)
        self._group = group_of(self._base) or "F keys"

    async def pick(self) -> str | None:
        """Opens the window; the key's name ("ctrl+shift+k"), or None when it was closed without Use."""
        with ui.dialog() as dialog, ui.card().classes("w-[34rem] max-w-full gap-3"):
            ui.label("Which key starts the flow").classes("text-lg font-semibold")
            self._name = ui.label().classes("font-mono text-base text-primary")
            with ui.row().classes("items-center gap-4"):
                self._ticks = {m: ui.checkbox(title, value=m in self._held, on_change=self._show).props("dense")
                               for m, title in MODIFIER_TITLES.items()}
            self._groups()
            self._keys()
            with ui.expansion("Press it, or type its name", icon="keyboard").props("dense").classes("w-full"):
                with ui.row().classes("items-center gap-3") as catcher:
                    self._listen = ui.button("Press the key", icon="keyboard",
                                             on_click=lambda: self._wait(catcher)).props("no-caps outline")
                    self._hint = ui.label("Click the button, then press the key (also with Ctrl, Alt, Shift).") \
                        .classes("text-xs opacity-70")
                catcher.on("tbkey", lambda e: self._pressed(e.args.get("detail") or {}), args=["detail"])
                self._typed = ui.input("Its name", value="" if group_of(self._base) else self._base,
                                       on_change=lambda e: self._take(str(e.value or ""), typed=True)) \
                    .props("dense outlined clearable").classes("w-full") \
                    .tooltip("For a key no group has: its name shows under Connections → Keyboard when pressed")
            ui.label("The key works in every window on this PC, not only here.").classes("text-xs opacity-60")
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
                ui.button("Use", on_click=lambda: dialog.submit(self._chosen() or None)).props("unelevated no-caps")
            self._show()
        result = await dialog
        dialog.delete()
        return result

    def _open(self, group: str) -> None:
        self._group = group
        self._groups.refresh()
        self._keys.refresh()

    @ui.refreshable_method
    def _groups(self) -> None:
        """The groups as buttons that wrap onto a second row on a phone."""
        with ui.row().classes("w-full gap-1"):
            for title in KEY_GROUPS:
                ui.button(title, on_click=lambda title=title: self._open(title)) \
                    .props(f"{'unelevated color=primary' if title == self._group else 'flat'} no-caps dense") \
                    .classes("px-3")

    def _take(self, base: str, typed: bool = False) -> None:
        self._base = base.strip().lower()
        if not typed:
            self._typed.set_value("")
        self._keys.refresh()
        self._show()

    @ui.refreshable_method
    def _keys(self) -> None:
        with ui.element("div").classes("w-full grid gap-1") \
                .style("grid-template-columns: repeat(auto-fill, minmax(5.5rem, 1fr))"):
            for name, shown in KEY_GROUPS.get(self._group, []):
                ui.button(shown, on_click=lambda name=name: self._take(name)) \
                    .props(f"{'unelevated color=primary' if name == self._base else 'outline'} no-caps dense") \
                    .classes("min-h-[2.5rem]")
        note = GROUP_NOTES.get(self._group)
        if note:
            ui.label(note).classes("text-xs opacity-70")

    def _chosen(self) -> str:
        return KeyName.join([m for m, tick in self._ticks.items() if tick.value], self._base) if self._base else ""

    def _show(self) -> None:
        self._name.set_text(self._chosen() or "no key yet")

    def _wait(self, catcher: ui.element) -> None:
        self._listen.props("color=warning")
        self._hint.set_text("Press the key now…")
        ui.run_javascript(LISTEN % catcher.id)

    def _pressed(self, key: dict) -> None:
        self._listen.props(remove="color")
        base = BrowserKey.base(str(key.get("code") or ""), str(key.get("key") or ""))
        if not base:
            self._hint.set_text("That key has no name here. Press it with Connections → Keyboard open: its "
                                "name shows there as Last special key, and you can type it under Its name.")
            return
        self._hint.set_text("Got it. Press the button again for another key.")
        for modifier in ORDER:
            self._ticks[modifier].set_value(bool(key.get(modifier)))
        if group_of(base):
            self._open(group_of(base))
            self._take(base)
        else:
            self._typed.set_value(base)  # its on_change takes it
