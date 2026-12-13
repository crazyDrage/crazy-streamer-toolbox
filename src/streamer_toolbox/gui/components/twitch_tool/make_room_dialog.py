from nicegui import ui

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem
from streamer_toolbox.core.interfaces.local_redeems import LocalRedeems


class MakeRoomDialog:
    """Twitch is full (his 12-11: "it needs to tell which one can be deleted and wait"): shows what's on Twitch,
    takes the ones he picks off, and waits until `needed` fit. Dashboard rewards can't be taken off from here:
    he deletes one on the dashboard and presses Check again. open() gives True when there is room now (go on),
    False when he cancelled."""

    def __init__(self, redeems: LocalRedeems, needed: int) -> None:
        self._redeems = redeems
        self._needed = needed
        self._busy = False

    async def open(self) -> bool:
        with ui.dialog().props("persistent") as dialog, ui.card().classes("w-[560px] max-w-[96vw] gap-2"):
            self._dialog = dialog
            ui.label("Twitch is full").classes("text-lg font-semibold")
            ui.label("Taking a redeem off deletes it on Twitch: redeems still waiting get their points back. It "
                     "stays in your list, and its flows stay connected.").classes("text-sm opacity-80")
            self._view()
        await self._check()
        ok = await dialog
        dialog.delete()
        return bool(ok)

    @ui.refreshable_method
    def _view(self) -> None:
        on = sorted((r for r in self._redeems.all() if r.on_twitch), key=lambda r: r.title.casefold())
        free = self._redeems.limit - len(on)
        ui.label(f"On Twitch: {len(on)} / {self._redeems.limit}. Needed free: {self._needed}, free now: "
                 f"{max(0, free)}").classes("font-semibold")
        mine = [r for r in on if r.reward.by_toolbox]
        theirs = [r for r in on if not r.reward.by_toolbox]
        with ui.scroll_area().classes("w-full h-[50vh] border rounded"):
            for redeem in mine:
                self._row(redeem)
            if theirs:
                ui.label("Made on Twitch's dashboard: delete them there, then Check again") \
                    .classes("text-xs opacity-70 pt-2 px-2")
                for redeem in theirs:
                    ui.label(f"{redeem.title} · {redeem.reward.cost}").classes("text-sm px-2 opacity-70")
        with ui.row().classes("w-full justify-end gap-2"):
            ui.button("Cancel", on_click=lambda: self._dialog.submit(False)).props("flat no-caps")
            ui.button("Check again", icon="refresh", on_click=self._check).props("flat no-caps")
            ui.button("Go on", icon="check", on_click=lambda: self._dialog.submit(True)) \
                .props("unelevated no-caps").set_enabled(free >= self._needed)

    def _row(self, redeem: LocalRedeem) -> None:
        with ui.row().classes("items-center w-full no-wrap gap-2 px-2 py-1"):
            ui.element("div").classes("w-3 h-3 rounded-full shrink-0").style(f"background:{redeem.reward.color}")
            ui.label(redeem.title).classes("flex-1 truncate")
            if redeem.group:
                ui.badge(redeem.group, color="grey-7")
            ui.label(str(redeem.reward.cost)).classes("text-xs opacity-60")
            ui.button("Take off", icon="remove_circle_outline", on_click=lambda: self._take_off(redeem)) \
                .props("flat dense no-caps")

    async def _take_off(self, redeem: LocalRedeem) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            await self._redeems.take_off([redeem.id])
        except Exception as e:
            ui.notify(f"Twitch said no: {e}", type="negative", multi_line=True)
        finally:
            self._busy = False
        await self._check()

    async def _check(self) -> None:
        try:
            await self._redeems.refresh()
        except Exception as e:
            ui.notify(f"Can't read Twitch: {e}", type="negative", multi_line=True)
        self._view.refresh()
