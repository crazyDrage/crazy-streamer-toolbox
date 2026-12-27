from datetime import datetime, timedelta

from nicegui import ui

from streamer_toolbox.core.values.time_of_day import time_of_day_text


class TimeOfDayButton:
    """A clock button next to a field that holds a time of day (his 12-24: the input kind Time). It opens a small
    window with a clock (24 h, big enough for a finger on the tablet); OK puts the time into the field as 20:00."""

    @staticmethod
    def add(field: ui.input | ui.select) -> None:
        async def pick() -> None:
            with ui.dialog() as dialog, ui.card().classes("items-center gap-2"):
                clock = ui.time(value=TimeOfDayButton.start(field.value)).props("format24h")
                with ui.row().classes("w-full justify-end gap-2"):
                    ui.button("Now", on_click=lambda: clock.set_value(datetime.now().strftime("%H:%M"))) \
                        .props("flat no-caps")
                    ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
                    ui.button("OK", on_click=lambda: dialog.submit(clock.value)).props("unelevated no-caps")
            picked = await dialog
            dialog.delete()
            if picked:
                field.set_value(picked)

        ui.button(icon="schedule", on_click=pick).props("flat round dense").tooltip("Pick a time")

    @staticmethod
    def start(value: object) -> str:
        """What the clock shows when it opens: the field's time, or the next full quarter hour."""
        try:
            return time_of_day_text(value)[:5]
        except ValueError:
            soon = datetime.now() + timedelta(minutes=15)
            return soon.replace(minute=soon.minute - soon.minute % 15).strftime("%H:%M")
