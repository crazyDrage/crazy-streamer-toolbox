from datetime import datetime

from nicegui import ui

# (what it is, the code): the buttons add the code; each button also shows what it gives right now
PIECES = {
    "Time": [("Hour 00-23", "%H"), ("Hour 01-12", "%I"), ("AM / PM", "%p"), ("Minute 00-59", "%M"),
             ("Second 00-59", "%S")],
    "Date": [("Day 01-31", "%d"), ("Month 01-12", "%m"), ("Month name", "%B"), ("Month short", "%b"),
             ("Year", "%Y"), ("Year short", "%y"), ("Weekday", "%A"), ("Weekday short", "%a")],
    "Between": [("Colon", ":"), ("Dot", "."), ("Dash", "-"), ("Slash", "/"), ("Space", " "), ("Comma", ", ")],
}
READY = ("%H:%M", "%H:%M:%S", "%I:%M %p", "%d.%m.%Y", "%Y-%m-%d", "%m/%d/%Y", "%A, %d %B %Y", "%d.%m.%Y %H:%M")


def shown(text: str, moment: datetime) -> str:
    """What a format gives at that moment; a broken one says so instead of failing."""
    try:
        return moment.strftime(text) if text else ""
    except ValueError:
        return "(this format doesn't work)"


class TimeFormatDialog:
    """The Format field's builder for Get date and time (his 12-22: "The Format input needs an string builder
    popup ... buttons and examples"): buttons add hour, minute, day, ... and what goes between them; a line shows
    what it gives right now; OK puts it into the field. The codes are the ones the box always took (%H = hour),
    so formats typed before keep working."""

    def __init__(self, current: str) -> None:
        self._text = current or ""

    async def pick(self) -> str | None:
        """Opens the window; the format, or None when it was closed without OK."""
        now = datetime.now()
        with ui.dialog() as dialog, ui.card().classes("w-[36rem] max-w-full gap-3"):
            ui.label("Build the format").classes("text-lg font-semibold")
            with ui.row().classes("items-center no-wrap w-full gap-2"):
                self._field = ui.input("Format", value=self._text, on_change=lambda e: self._typed(e.value)) \
                    .props("outlined dense clearable").classes("flex-1 font-mono")
                ui.button(icon="backspace", on_click=self._back).props("flat round dense") \
                    .tooltip("Take the last piece away")
            self._result = ui.label().classes("text-base text-primary")
            for title, pieces in PIECES.items():
                ui.label(title).classes("text-sm font-semibold -mb-2")
                with ui.element("div").classes("w-full grid gap-1") \
                        .style("grid-template-columns: repeat(auto-fill, minmax(7.5rem, 1fr))"):
                    for name, code in pieces:
                        example = shown(code, now) if code.startswith("%") else f"“{code}”"
                        with ui.button(on_click=lambda code=code: self._add(code)) \
                                .props("outline no-caps dense").classes("min-h-[3rem]"):
                            with ui.column().classes("gap-0 items-center"):
                                ui.label(name).classes("text-sm")
                                ui.label(example).classes("text-xs opacity-70")
            ui.label("Ready-made").classes("text-sm font-semibold -mb-2")
            with ui.row().classes("w-full gap-1"):
                for ready in READY:
                    ui.button(shown(ready, now), on_click=lambda ready=ready: self._set(ready)) \
                        .props("flat no-caps dense").classes("px-2").tooltip(ready)
            ui.label("Any other text can be typed into Format as it is. Names (month, weekday) come in the PC's "
                     "language.").classes("text-xs opacity-60")
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
                ui.button("OK", on_click=lambda: dialog.submit(self._text)).props("unelevated no-caps")
            self._show()
        result = await dialog
        dialog.delete()
        return result

    def _typed(self, value: str | None) -> None:
        self._text = value or ""
        self._show()

    def _set(self, text: str) -> None:
        self._field.set_value(text)  # its on_change shows it

    def _add(self, code: str) -> None:
        self._set(self._text + code)

    def _back(self) -> None:
        text = self._text
        cut = 2 if len(text) >= 2 and text[-2] == "%" else 1
        self._set(text[:-cut])

    def _show(self) -> None:
        self._result.set_text(f"Now: {shown(self._text, datetime.now())}" if self._text else
                              f"Empty: date and time, {datetime.now():%Y-%m-%d %H:%M}")
