import json
import re
from collections.abc import Callable
from typing import Any

import websockets
from nicegui import ui

from streamer_toolbox.connections.fansly.fansly_api import FanslyApi
from streamer_toolbox.connections.fansly.boxes.send_chat_message import SendChatMessage
from streamer_toolbox.connections.fansly.fansly_news import FanslyNews
from streamer_toolbox.connections.fansly.session_claim import SessionClaim
from streamer_toolbox.connections.websocket.line_connection import LineConnection
from streamer_toolbox.connections.websocket.request_socket import RequestSocket
from streamer_toolbox.core.connections import connection_kinds
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.connections.connection_status import ConnectionStatus
from streamer_toolbox.core.connections.not_connected_error import NotConnectedError
from streamer_toolbox.core.connections.secret_file import SecretFile
from streamer_toolbox.core.connections.setting_field import SettingField
from streamer_toolbox.core.events.event_bus import EventBus
from streamer_toolbox.gui.components.outside_link import outside_link

FANSLY_URL = "wss://chatws.fansly.com/?v=3"
JOIN = 46001
KEEP_ALIVE = (10.0, "p")  # the website sends a plain "p" every 10 s
MANAGEMENT = "https://fansly.com/creator/management"  # where a Management Session is made (his 12-10)
# how it reaches his chat: one or the other, never both (his 12-11: "we should choose between chat room or token")
WAYS = {"chatroom": "Chatroom: reads the chat, no login",
        "session": "Management Session: reads and writes; the chatroom comes from the session"}


class FanslyConnection(LineConnection):
    """Fansly, through the chat socket its website uses (Fansly has no public API; he OK'd this one for
    reading, 2026-10-17): it joins his chatroom and turns what comes in into `fansly.chat`, `fansly.tip` (also the
    toolbox's `tip`) and `fansly.sub` events (FanslyNews).

    Two ways, he picks one on the tab (`way`; his 12-11: "we should choose between chat room or token, and not
    use both"):
    - "chatroom" (the default): the chatroom typed on the tab (`chatroom`, with Remove). No login, read only.
    - "session": a Management Session (his 12-10, made at fansly.com/creator/management with every permission
      off, claimed from its link by a SessionClaim, token in config/secrets/fansly_session.txt). The chatroom is
      the session's own (`session_chatroom`, asked from Fansly at a claim, at Check and at start when it isn't
      known yet), never the typed one. It can also write (Send chat message) and see who is in the chat
      (FanslyApi).
    Built from what github.com/ZerGo0/fansly.streamerbot recorded; chat messages seen on his real chatroom
    (2026-10-17), tips and subs not yet. Off until switched on."""

    id = "fansly"
    title = "Fansly"
    icon = "forum"
    kind = connection_kinds.PLATFORM

    def __init__(self, settings: dict[str, Any], events: EventBus, url: str = FANSLY_URL,
                 connect: Callable[..., Any] = websockets.connect, retry_delay: float = 5.0,
                 beat: tuple[float, dict[str, Any] | str] = KEEP_ALIVE, session: SecretFile | None = None,
                 claimer: SessionClaim | None = None, api: FanslyApi | None = None,
                 save_settings: Callable[[dict[str, Any]], None] | None = None) -> None:
        self._events = events
        self._save_settings = save_settings
        self._session = session
        self._claimer = claimer
        self._api = api or (FanslyApi(session) if session is not None else None)
        self._address = url
        self._news = FanslyNews()
        super().__init__({"chatroom": "", "way": "chatroom", "session_chatroom": ""}, settings, connect,
                         retry_delay, beat)

    @property
    def way(self) -> str:
        return "session" if self._settings.get("way") == "session" else "chatroom"

    def fields(self) -> list[SettingField]:
        if self.way == "session":
            return []  # the chatroom comes from the session
        return [SettingField("chatroom", "Your chatroom", hint="the chat's address or the number at its end "
                             "(Fansly → Streaming → the 3 dots next to the chat → Copy Chat Url)")]

    def add_gui_settings(self) -> None:
        ui.separator()
        ui.label("How the toolbox reaches your Fansly chat").classes("font-semibold")
        ui.radio(WAYS, value=self.way, on_change=lambda e: self._pick_way(e.value)).props("dense")
        if self.way == "chatroom":
            if str(self._settings.get("chatroom") or "").strip():
                ui.button("Remove chatroom", icon="backspace", on_click=self._remove_chatroom) \
                    .props("flat dense no-caps color=grey")
            ui.label("The toolbox reads your chatroom like a viewer would. It can't write in it.") \
                .classes("text-sm opacity-80")
        elif self._session is not None and self._claimer is not None:
            self._session_settings()
        ui.label("Fansly has no official API: this uses the chat connection of Fansly's own website, so it can "
                 "stop working when Fansly changes it. Chat messages were tried, tips and subs not yet. What comes in: "
                 "chat messages, tips (also as the toolbox's Tip trigger and Tip alert) and new subs.") \
            .classes("text-xs opacity-60")

    async def _pick_way(self, way: str) -> None:
        if way == self.way:
            return
        await self._change({"way": way})
        ui.navigate.reload()  # the chatroom field comes or goes

    async def _remove_chatroom(self) -> None:
        await self._change({"chatroom": ""})
        ui.notify("Chatroom removed")
        ui.navigate.reload()

    async def _change(self, values: dict[str, Any]) -> None:
        """Keeps changed settings; a running connection joins what they now say (or stops with why not)."""
        if self._save_settings is not None:
            self._save_settings(values)
        else:
            self.configure({**self._settings, **values})
        if self._settings["enabled"]:
            await self.start()

    # ---- the chatroom it joins ----

    def chatroom(self) -> str:
        """The chatroom of the way he picked; ValueError with words when there is none yet."""
        return room_for(self._settings)

    async def start(self) -> None:
        if self.way == "session" and not self._settings.get("session_chatroom"):
            try:
                await self._learn_chatroom()
            except Exception as error:  # the status says it; the socket can't join without a chatroom
                self._set_status(ConnectionStatus(ConnectionState.ERROR, f"Fansly: {error}"))
                return
        await super().start()

    async def test(self, settings: dict[str, Any]) -> ConnectionStatus:
        if settings.get("way") == "session" and not settings.get("session_chatroom"):
            try:
                settings = {**settings, "session_chatroom": await self._session_room()}
            except Exception as error:
                return ConnectionStatus(ConnectionState.ERROR, f"Fansly: {error}")
        return await super().test(settings)

    async def _session_room(self) -> str:
        if self._api is None or not self.has_session():
            raise PermissionError("no Management Session yet: claim one below")
        room = await self._api.my_chatroom()
        if not room:
            raise RuntimeError("Fansly didn't say which chatroom the session's account has")
        return room

    async def _learn_chatroom(self) -> str:
        """The session's own chatroom, asked from Fansly and kept (only its number: the answer also holds his
        stream key)."""
        room = await self._session_room()
        if room != self._settings.get("session_chatroom"):
            if self._save_settings is not None:
                self._save_settings({"session_chatroom": room})
            else:
                self.configure({**self._settings, "session_chatroom": room})
        return room

    # ---- the Management Session (his 12-10) ----

    def has_session(self) -> bool:
        return self._session is not None and bool(self._session.read_or_empty())

    async def claim_session(self, link: str) -> str:
        """Claims a Management Session from its link, keeps its token and asks for its chatroom. Gives one line
        for him."""
        if self._session is None or self._claimer is None:
            raise RuntimeError("Fansly: claiming isn't set up in this toolbox")
        self._session.write(await self._claimer.claim(link))
        try:
            room = await self._learn_chatroom()
        except Exception as error:  # e.g. not added on Fansly's page yet
            return f"Management Session claimed. Its chatroom couldn't be asked yet: {error}"
        if self._settings["enabled"]:
            await self.start()  # join it now
        return f"Management Session claimed; its chatroom is {room}"

    def forget_session(self) -> None:
        if self._session is not None:
            self._session.write("")
        if self._settings.get("session_chatroom"):
            if self._save_settings is not None:
                self._save_settings({"session_chatroom": ""})
            else:
                self.configure({**self._settings, "session_chatroom": ""})

    async def send_chat(self, message: str) -> None:
        """Writes in his chatroom as the Management Session."""
        if not self._settings["enabled"]:
            raise NotConnectedError("Fansly is switched off under Connections → Fansly")
        if not str(message).strip():
            raise ValueError("Fansly: the message is empty")
        await self._api_ready("writing in chat").send_chat(await self._session_chatroom(), message)

    def boxes(self) -> list:
        return [SendChatMessage(self)]

    async def chatters(self) -> list[dict[str, str]]:
        """Who is in his chatroom now: {id, username, display_name}. Needs the Management Session."""
        api = self._api_ready("who is in your chat")
        return await api.chatters(await self._session_chatroom())

    def _api_ready(self, what: str) -> FanslyApi:
        if self.way != "session":
            raise PermissionError(f"Fansly: {what} needs the Management Session: pick it on the Fansly tab "
                                  "(Connections → Fansly)")
        if self._api is None or not self.has_session():
            raise PermissionError(f"Fansly: {what} needs a Management Session: claim one on the Fansly tab "
                                  "(Connections → Fansly)")
        return self._api

    async def _session_chatroom(self) -> str:
        return str(self._settings.get("session_chatroom") or "") or await self._learn_chatroom()

    def _session_settings(self) -> None:
        ui.label("Not your normal Fansly login: a session of its own, with every permission off.") \
            .classes("text-sm opacity-80")
        self._session_state()

    @ui.refreshable_method
    def _session_state(self) -> None:
        if self.has_session():
            with ui.row().classes("items-center gap-2"):
                ui.icon("check_circle", color="positive")
                ui.label("Management Session claimed").classes("text-sm")
                ui.button("Check", icon="fact_check", on_click=self._check_session).props("flat dense no-caps") \
                    .tooltip("Asks Fansly for its chatroom and who is in your chat now, to see that the session works")
                ui.button("Forget", icon="delete", on_click=self._forget).props("flat dense no-caps color=grey") \
                    .tooltip("Deletes the toolbox's copy. Remove the session on Fansly too, under Management")
            return
        ui.label("1. Make one on Fansly: Management → new Management Session, every permission off, Save, then copy "
                 "its claim link.").classes("text-sm")
        outside_link("Open Fansly's Management page", MANAGEMENT).classes("text-sm")
        ui.label("2. Paste the claim link here and press Claim.").classes("text-sm")
        with ui.row().classes("items-center gap-2 w-full no-wrap"):
            link = ui.input("Claim link", password=True, password_toggle_button=True,
                            placeholder="https://fansly.com/managementsession/claim/...") \
                .props("outlined dense").classes("flex-1")
            claim = ui.button("Claim", icon="key").props("unelevated no-caps")
        ui.label("3. The toolbox claims it by itself. Only if Fansly doesn't let it, a browser window of its own "
                 "opens (logged out, like a private window): press Continue on Fansly's page there. The window "
                 "closes by itself.").classes("text-sm")
        ui.label("4. On Fansly's Management page, add the session (it shows up there after the claim). Until then "
                 "Fansly answers \"unauthorized\".").classes("text-sm")

        async def run() -> None:
            claim.disable()
            try:
                said = await self.claim_session(link.value or "")
            except Exception as error:
                ui.notify(f"Not claimed: {error}", type="warning", multi_line=True)
                return
            finally:
                claim.enable()
            ui.notify(said, type="positive", multi_line=True)
            self._session_state.refresh()

        claim.on_click(run)

    async def _check_session(self) -> None:
        try:
            room = await self._learn_chatroom()
            found = await self.chatters()
        except Exception as error:
            ui.notify(f"Fansly: {error}", type="warning", multi_line=True)
            return
        ui.notify(f"The Management Session works: chatroom {room}, {len(found)} in your chat now", type="positive",
                  multi_line=True)

    def _forget(self) -> None:
        self.forget_session()
        ui.notify("The toolbox's copy is deleted. Remove the session on Fansly too (Management).")
        self._session_state.refresh()

    def _url(self, settings: dict[str, Any]) -> str:
        room_for(settings)
        return self._address

    def _facts(self) -> tuple[tuple[str, str], ...]:
        return (("Chatroom", self.chatroom()),
                ("Reaches it with", "Management Session" if self.way == "session" else "chatroom (read only)"))

    async def _opened(self, line: RequestSocket) -> None:
        await line.send({"t": JOIN, "d": json.dumps({"chatRoomId": self.chatroom()})})

    async def _message(self, message: dict[str, Any]) -> None:
        for kind, data in self._news.news(message):
            self._events.publish(kind, data)


def room_for(settings: dict[str, Any]) -> str:
    """The chatroom to join for these settings: the session's own with way = session, else the typed one."""
    if settings.get("way") == "session":
        room = str(settings.get("session_chatroom") or "")
        if not room:
            raise ValueError("The Management Session's chatroom isn't known yet: claim a session, or press Check")
        return room
    return chatroom_id(settings)


def chatroom_id(settings: dict[str, Any]) -> str:
    """The typed chatroom's number, from the number or the whole address; ValueError with words when there is
    none."""
    found = re.search(r"(\d{6,})/?\s*$", str(settings.get("chatroom") or ""))
    if found is None:
        raise ValueError("No chatroom yet: paste your Fansly chat's address (Copy Chat Url) or the number at its end")
    return found.group(1)
