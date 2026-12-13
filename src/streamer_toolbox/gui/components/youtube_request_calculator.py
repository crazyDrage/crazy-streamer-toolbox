from collections.abc import Callable

from nicegui import ui

from streamer_toolbox.connections.youtube.youtube_quota import (DAY_POINTS, FASTEST, LOOK_SECONDS, SEND,
                                                                 fastest_chat, quota_day)


class YouTubeRequestCalculator:
    """The YouTube tab's Request calculator (his 12-11): a window where he types how long he is live a day, how
    many chat messages the toolbox sends and how many accounts listen, tries the two request speeds, and sees
    what a day costs of the 10 000 points (youtube_quota.quota_day), part by part. It offers the fastest chat
    speed that still fits. use(chat seconds, subscriber seconds) saves the speeds."""

    def __init__(self, chat_seconds: float, subscriber_seconds: float, accounts: int,
                 use: Callable[[float, float], None]) -> None:
        self._chat_seconds = chat_seconds
        self._subscriber_seconds = subscriber_seconds
        self._accounts = accounts
        self._use = use

    def open(self) -> None:
        with ui.dialog() as dialog, ui.card().classes("w-[36rem] max-w-full gap-3"):
            with ui.row().classes("items-center w-full no-wrap"):
                ui.label("Request calculator").classes("text-lg font-semibold")
                ui.space()
                ui.button(icon="close", on_click=dialog.close).props("flat round dense")
            ui.label(f"Your Google app has {DAY_POINTS:,} points a day. Type your usual day:") \
                .classes("text-sm opacity-80")
            with ui.row().classes("gap-3 w-full"):
                hours = ui.number("Hours live a day", value=4, min=0, max=24, step=0.5, format="%g").classes("w-36")
                sent = ui.number("Messages the toolbox sends", value=0, min=0, step=1, format="%g") \
                    .classes("w-48")
                accounts = ui.number("Accounts that listen", value=self._accounts, min=1, step=1, format="%g") \
                    .classes("w-40")
            with ui.row().classes("gap-3 w-full"):
                chat = ui.number("Ask the chat every (seconds)", value=self._chat_seconds, min=FASTEST, step=1,
                                 format="%g").classes("w-52")
                subscribers = ui.number("Check subscribers every (seconds)", value=self._subscriber_seconds, min=0,
                                        step=10, format="%g").classes("w-60")
            result = ui.column().classes("w-full gap-1")

            def number(field: ui.number, fallback: float) -> float:
                return float(field.value) if field.value is not None else fallback

            def show() -> None:
                live, every, check = number(hours, 0), number(chat, FASTEST), number(subscribers, 0)
                count, messages = max(int(number(accounts, 1)), 1), max(int(number(sent, 0)), 0)
                day = quota_day(live, every, check, count, messages)
                result.clear()
                with result:
                    with ui.grid(columns="1fr auto").classes("w-full gap-x-4 gap-y-0 text-sm"):
                        for text, points in (
                                (f"Looking for a stream while you are not live (every {LOOK_SECONDS:g} s)",
                                 day.looking),
                                ("Asking the chat while you are live", day.chat),
                                ("Checking for new subscribers" if check > 0 else "Checking for new subscribers (off)",
                                 day.subscribers),
                                (f"Sending chat messages ({SEND} each)", day.sending)):
                            ui.label(text)
                            ui.label(f"{points:,}").classes("text-right tabular-nums")
                        ui.label("A day").classes("font-semibold")
                        ui.label(f"{day.total:,} of {DAY_POINTS:,}").classes(
                            "text-right font-semibold tabular-nums " + ("text-positive" if day.fits
                                                                         else "text-negative"))
                    ui.linear_progress(min(day.total / DAY_POINTS, 1), show_value=False,
                                       color="positive" if day.fits else "negative").classes("mt-1")
                    if not day.fits:
                        ui.label("Too much: on such a day YouTube stops answering when the points run out, until "
                                 "midnight Pacific time.").classes("text-sm text-negative")
                    best = fastest_chat(live, check, count, messages)
                    with ui.row().classes("items-center gap-2"):
                        if best is None:
                            ui.label("Even without the chat this is too much: check subscribers less often, or "
                                     "send fewer messages.").classes("text-sm")
                        else:
                            ui.label(f"The fastest chat that fits: every {best:g} seconds.").classes("text-sm")
                            if best != every:
                                ui.button("Take it", on_click=lambda: setattr(chat, "value", best)) \
                                    .props("flat dense no-caps")
                    ui.label("The most it uses: YouTube may tell the toolbox to ask the chat more slowly.") \
                        .classes("text-xs opacity-60")

            for field in (hours, sent, accounts, chat, subscribers):
                field.on_value_change(show)
            show()

            def use() -> None:
                self._use(max(number(chat, FASTEST), FASTEST), max(number(subscribers, 0), 0))
                dialog.close()

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=dialog.close).props("flat no-caps")
                ui.button("Use these", icon="check", on_click=use).props("unelevated no-caps") \
                    .tooltip("Saves Ask the chat every and Check for new subscribers every")
        dialog.on("hide", dialog.delete)
        dialog.open()
