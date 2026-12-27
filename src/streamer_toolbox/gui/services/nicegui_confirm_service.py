import logging
from collections.abc import Callable
from typing import Any, Optional

from nicegui import ui

from streamer_toolbox.core.interfaces.confirm_service import ConfirmService
from streamer_toolbox.core.popups.pick_answer import CANCELLED, PICKED, PickAnswer
from streamer_toolbox.gui.components.pick_list import PickList
from streamer_toolbox.gui.services.confirm_round import ConfirmRound
from streamer_toolbox.gui.services.open_pages import OpenPages

log = logging.getLogger(__name__)


class NiceGuiConfirmService(ConfirmService):
    """Shows the question as a dialog in every open toolbox page (PC, phone, tablet); first answer wins."""

    def __init__(self, pages: OpenPages) -> None:
        self._pages = pages

    async def ask(self, question: str, timeout: float = 20.0) -> Optional[bool]:
        def yes_no(round_: ConfirmRound) -> None:
            # big targets: this gets answered mid-stream, often on a phone or tablet
            with ui.row().classes("w-full no-wrap gap-3"):
                ui.button("Yes", icon="check", on_click=lambda: round_.answer(True)) \
                    .props("color=positive unelevated no-caps size=lg").classes("flex-1 h-14")
                ui.button("No", icon="close", on_click=lambda: round_.answer(False)) \
                    .props("color=negative unelevated no-caps size=lg").classes("flex-1 h-14")

        return await self._everywhere(question, yes_no, timeout)

    async def pick(self, question: str, items: list[Any], timeout: float = 60.0) -> PickAnswer:
        def one_of(round_: ConfirmRound) -> None:
            PickList(items, lambda item: round_.answer(PickAnswer(PICKED, item))).build()
            ui.button("Cancel", icon="close", on_click=lambda: round_.answer(PickAnswer(CANCELLED))) \
                .props("flat no-caps size=lg").classes("w-full h-14")

        return await self._everywhere(question, one_of, timeout) or PickAnswer()

    async def _everywhere(self, question: str, build: Callable[[ConfirmRound], None], timeout: float) -> Any:
        """The question with what `build` draws below it, on every open page; the first answer, None without one."""
        clients = self._pages.clients()
        if not clients:
            log.info("no GUI open, cannot ask: %s", question)
            return None
        round_ = ConfirmRound()
        dialogs = []
        try:
            for client in clients:
                with client:
                    with ui.dialog().props("persistent") as dialog, \
                            ui.card().classes("w-[28rem] max-w-full p-6 gap-5"):
                        ui.label(question).classes("text-xl font-semibold")
                        build(round_)
                    dialog.open()
                dialogs.append(dialog)
            return await round_.wait(timeout)
        finally:
            for dialog in dialogs:
                if not dialog.is_deleted:
                    dialog.delete()
