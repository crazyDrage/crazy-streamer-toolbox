from nicegui import ui

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem
from streamer_toolbox.core.interfaces.local_redeems import LocalRedeems

EVERY = 3.0  # seconds between two looks at Twitch while it waits


class MoveRedeemDialog:
    """Moves a dashboard reward to the toolbox (his 12-11, answer 1a), so the toolbox can take it off Twitch and
    put it on again. The toolbox can't delete a dashboard reward and Twitch takes no second reward with the same
    title, so: he deletes it on the dashboard, this window waits until Twitch no longer has it, then the toolbox
    makes it again with the same settings. Its flows stay connected (they keep the redeem's own id). Its picture
    can't come along: Twitch's API takes no pictures. open() gives True when it was moved."""

    def __init__(self, redeems: LocalRedeems, redeem: LocalRedeem) -> None:
        self._redeems = redeems
        self._redeem = redeem
        self._busy = False

    async def open(self) -> bool:
        with ui.dialog().props("persistent") as dialog, ui.card().classes("w-[520px] max-w-[96vw] gap-2"):
            self._dialog = dialog
            ui.label(f"Move {self._redeem.title} to the toolbox").classes("text-lg font-semibold")
            ui.label("1. Delete it on Twitch: Creator Dashboard → Viewer Rewards → Channel Points → Manage "
                     "Rewards. Redeems still waiting get their points back.")
            ui.label("2. This window waits. Once it's gone, the toolbox makes it again, with the same settings.")
            ui.label("Its flows stay connected. Its own picture can't come along (Twitch's API takes no pictures): "
                     "it gets Twitch's default one.").classes("text-sm opacity-70")
            self._state = ui.label("Waiting for it to be deleted on Twitch...").classes("font-semibold")
            ui.spinner(size="md")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("flat no-caps")
        timer = ui.timer(EVERY, self._look)
        moved = await dialog
        timer.cancel()
        dialog.delete()
        return bool(moved)

    async def _look(self) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            await self._redeems.refresh()
            now = next((r for r in self._redeems.all() if r.id == self._redeem.id), None)
            if now is None or now.on_twitch:
                self._busy = False
                return
        except Exception as e:  # Twitch didn't answer: look again next time
            self._state.set_text(f"Can't read Twitch now: {e}")
            self._busy = False
            return
        self._state.set_text("Deleted on Twitch: making it again...")
        try:
            await self._redeems.put_on([self._redeem.id])
        except Exception as e:  # stays busy: no second try every 3 s; it's in the list, its switch puts it on
            self._state.set_text(f"Not made again: {e}. It's in your list: switch On Twitch on later.")
            return
        ui.notify(f"{self._redeem.title} belongs to the toolbox now", type="positive")
        self._dialog.submit(True)
