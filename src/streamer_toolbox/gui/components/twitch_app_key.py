from typing import TYPE_CHECKING

from nicegui import ui

from streamer_toolbox.gui.components.outside_link import outside_link

if TYPE_CHECKING:
    from streamer_toolbox.connections.twitch_connection import TwitchConnection

NEW_APP = "https://dev.twitch.tv/console/apps/create"


class TwitchAppKey:
    """The Twitch tab's app part (his 12-11: "a button to the twitch connection to add a custom bot key. Just in
    case someone wants to change it or The default one can't be used anymore"): which Twitch app the logins go
    through, the toolbox's own or one of his own, and "Use your own app key", a window with how to make one in
    Twitch's Developer Console and a field for its Client ID. A Public client needs no secret: Twitch's device
    login (link + code) works with the Client ID alone. Logins belong to one app, so after a change every
    account logs in again."""

    def __init__(self, twitch: "TwitchConnection") -> None:
        self._twitch = twitch

    def build(self) -> None:
        ui.separator()
        ui.label("Twitch app").classes("font-semibold")
        self._state()

    @ui.refreshable
    def _state(self) -> None:
        own = self._twitch.uses_own_app()
        with ui.row().classes("items-center gap-2 w-full no-wrap"):
            ui.icon("key" if own else "verified", color="primary").classes("shrink-0")
            if own:
                ui.label("Your own app key:").classes("text-sm")
                ui.label(self._twitch.client_id()).classes("text-xs opacity-70 break-all")
            else:
                ui.label("The toolbox's own app. Nothing to set up.").classes("text-sm")
        with ui.row().classes("gap-2"):
            ui.button("Change your app key" if own else "Use your own app key", icon="key",
                      on_click=self._open).props("outline no-caps")
            if own:
                ui.button("Back to the toolbox's app", on_click=lambda: self._set("")).props("flat no-caps")
        ui.label("Only needed if the toolbox's app stops working, or you want your own.") \
            .classes("text-xs opacity-60")

    def _open(self) -> None:
        with ui.dialog() as dialog, ui.card().classes("w-[38rem] max-w-full gap-3"):
            with ui.row().classes("items-center w-full no-wrap"):
                ui.label("Your own Twitch app key").classes("text-lg font-semibold")
                ui.space()
                ui.button(icon="close", on_click=dialog.close).props("flat round dense")
            with ui.row().classes("items-center gap-1"):
                ui.icon("open_in_new", size="xs").classes("opacity-70")
                outside_link("Open Twitch's Developer Console: Register Your Application", NEW_APP) \
                    .classes("text-sm font-medium")
            with ui.column().classes("gap-0 pl-2"):
                for line in ("Twitch asks for two-factor authentication on your account first, if it isn't on.",
                             "Name: anything Twitch doesn't have yet, e.g. yourname-toolbox.",
                             "OAuth Redirect URLs: http://localhost (the toolbox doesn't use it, Twitch wants "
                             "one).",
                             "Category: Application Integration.",
                             "Client Type: Public.",
                             "Press Create, then Manage on your app, and copy its Client ID."):
                    ui.label(f"• {line}").classes("text-sm")
            key = ui.input("Client ID", value=self._twitch.client_id() if self._twitch.uses_own_app() else "") \
                .classes("w-full")
            with ui.row().classes("items-center gap-2 no-wrap"):
                ui.icon("warning", color="warning").classes("shrink-0")
                ui.label("Every Twitch account logs in again after this (Connect, or Log in again on each "
                         "account): a login belongs to one app.").classes("text-sm")

            async def save() -> None:
                if not (key.value or "").strip():
                    ui.notify("Paste the Client ID first", type="warning")
                    return
                await self._set(key.value)
                dialog.close()

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=dialog.close).props("flat no-caps")
                ui.button("Save", icon="save", on_click=save).props("unelevated no-caps")
        dialog.on("hide", dialog.delete)
        dialog.open()

    async def _set(self, client_id: str) -> None:
        await self._twitch.set_own_app(client_id)
        self._state.refresh()
        ui.notify("Twitch app " + ("key saved" if client_id.strip() else "is the toolbox's own again") +
                  ": log your accounts in again", type="positive", multi_line=True)
