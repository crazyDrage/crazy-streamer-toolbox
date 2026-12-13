from typing import TYPE_CHECKING

from nicegui import ui

from streamer_toolbox.connections.youtube.youtube_quota import FASTEST
from streamer_toolbox.gui.components.youtube_request_calculator import YouTubeRequestCalculator

if TYPE_CHECKING:
    from streamer_toolbox.connections.youtube_connection import YouTubeConnection


class YouTubeRequestSettings:
    """The YouTube tab's two request speeds (his 12-11: "need a button with popup ... `request calculator`"): ask
    the chat every, check for new subscribers every. A change is saved and used at once, no Connect needed. The
    Request calculator (YouTubeRequestCalculator) shows what a day costs of Google's 10 000 points, and its
    Use these fills both."""

    def __init__(self, youtube: "YouTubeConnection") -> None:
        self._youtube = youtube

    def build(self) -> None:
        ui.separator()
        ui.label("Requests to YouTube").classes("font-semibold")
        ui.label("Every request costs points of your Google app's 10 000 a day. When they are used up, YouTube "
                 "stops answering until the next day (midnight, Pacific time).").classes("text-xs opacity-60")
        chat, subscribers = self._youtube.request_seconds()
        with ui.row().classes("items-start gap-4 w-full"):
            self._chat = ui.number("Ask the chat every (seconds)", value=chat, min=FASTEST, step=1,
                                   format="%g").classes("w-56")
            self._subscribers = ui.number("Check for new subscribers every (seconds)", value=subscribers, min=0,
                                          step=10, format="%g").classes("w-64")
        ui.label(f"The chat: only while you are live, at most every {FASTEST:g} seconds. New subscribers: all day, "
                 "only public subscriptions, 0 = off.").classes("text-xs opacity-60 -mt-2")
        for field in (self._chat, self._subscribers):
            field.on("blur", self._save)
            field.on("keydown.enter", self._save)
        ui.button("Request calculator", icon="calculate", on_click=self._calculate).props("outline no-caps")

    def _save(self) -> None:
        chat = self._chat.value if self._chat.value is not None else FASTEST
        subscribers = self._subscribers.value if self._subscribers.value is not None else 0
        if (float(chat), float(subscribers)) != self._youtube.request_seconds():
            self._youtube.set_request_seconds(float(chat), float(subscribers))
            self._chat.value, self._subscribers.value = self._youtube.request_seconds()
            ui.notify("Saved, used right away")

    def _calculate(self) -> None:
        def use(chat: float, subscribers: float) -> None:
            self._chat.value, self._subscribers.value = chat, subscribers
            self._save()

        YouTubeRequestCalculator(*self._youtube.request_seconds(),
                                 accounts=max(len(self._youtube.listening_accounts()), 1), use=use).open()
