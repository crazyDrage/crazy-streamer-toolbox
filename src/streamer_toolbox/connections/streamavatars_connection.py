import hmac
import logging
import secrets
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from nicegui import ui

from streamer_toolbox.connections.streamavatars.stream_avatars_bank import StreamAvatarsBank
from streamer_toolbox.connections.streamavatars.stream_avatars_folder import StreamAvatarsFolder
from streamer_toolbox.connections.streamavatars.stream_avatars_script import StreamAvatarsScript
from streamer_toolbox.core.connections import connection_kinds
from streamer_toolbox.core.connections.connection_base import ConnectionBase
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.connections.connection_status import ConnectionStatus
from streamer_toolbox.core.connections.secret_file import SecretFile
from streamer_toolbox.core.connections.setting_field import SettingField
from streamer_toolbox.core.interfaces.point_bank import PointBank
from streamer_toolbox.gui.components.outside_link import outside_link
from streamer_toolbox.gui.components.stream_avatars_setup_guide import StreamAvatarsSetupGuide

log = logging.getLogger(__name__)

DOCS = "https://docs.streamavatars.com/lua-scripting-api/api-reference-and-tips/events/bankcontroller"
WAITING = "waiting for Stream Avatars' script (it says hello every 10 s once Stream Avatars has connected)"
QUIET = 30.0  # seconds without a question from the script before it counts as gone
SCRIPT = "crazy_streamer_toolbox"  # the script's (and its command's) name in Stream Avatars


class StreamAvatarsConnection(ConnectionBase):
    """Stream Avatars (the Steam program with the viewers' little avatars) uses the toolbox's points instead of
    its own gold or Mix It Up's currency (his 12-22). Stream Avatars hosts nothing itself: its Lua script
    (StreamAvatarsScript) is its "Bank Controller" and asks the toolbox over HTTP
    (/connections/streamavatars/ask, api/stream_avatars_router.py); StreamAvatarsBank answers from whatever the
    Points page uses. His first wish was a websocket ("the connection should be for the websocket side"); tried on
    his PC with a stand-in toolbox, a socket's answers never reach the waiting bank function, so it is HTTP. The
    script says hello every 10 s: the status is green while they come.

    The key in the script's address keeps web pages in his browser out; it's made at the first look and kept in
    config/secrets/streamavatars_key.txt. "Write script into the folder" makes the script the way Stream Avatars'
    Create Script does: <its scripts folder>/crazy_streamer_toolbox/ with crazy_streamer_toolbox.lua and
    crazy_streamer_toolbox_settings.json (his 12-22: "you only need to make this files"). Which scripts folder:
    StreamAvatarsFolder, no field (his "we don't need the script folder. We have the program path"). Off until
    switched on."""

    id = "streamavatars"
    title = "Stream Avatars"
    icon = "groups"
    kind = connection_kinds.AVATAR
    program = ("StreamAvatars.exe",)
    script_name = SCRIPT

    def __init__(self, settings: dict[str, Any], key: SecretFile, bank: Callable[[], PointBank],
                 port: int = 8850, program_path: Callable[[], str] = lambda: "",
                 folder: StreamAvatarsFolder | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        super().__init__({}, settings)
        self._program_path = program_path  # the path set under Program on the tab (Linux finds the folder by it)
        self._folder = folder or StreamAvatarsFolder()
        self._key = key
        self._bank = StreamAvatarsBank(bank)
        self._port = port
        self._clock = clock
        self._heard = 0.0  # when the script last asked (clock); 0 = not since the toolbox started
        self._asked: set[str] = set()  # questions asked since the script was last heard after a quiet time

    def fields(self) -> list[SettingField]:
        return []

    async def start(self) -> None:
        self._set_status(self._now())

    async def stop(self) -> None:
        self._set_status(ConnectionStatus(ConnectionState.OFF))

    async def test(self, settings: dict[str, Any]) -> ConnectionStatus:
        return self._now()

    def key(self) -> str:
        """The key the script carries; made the first time it is asked for."""
        return self._key.read_or_empty() or self.new_key()

    def new_key(self) -> str:
        """A new key: a script with the old one is let in no more."""
        key = secrets.token_urlsafe(24)
        self._key.write(key)
        return key

    def address(self) -> str:
        return f"http://127.0.0.1:{self._port}/connections/streamavatars/ask?key={self.key()}"

    def script(self) -> str:
        return StreamAvatarsScript().text(self.address(), SCRIPT)

    async def keep_alive(self) -> None:
        """Turns the status yellow again when the script went quiet (Stream Avatars closed)."""
        self._set_status(self._now())

    def script_file(self) -> Path | None:
        """Where the script goes: <scripts folder>/crazy_streamer_toolbox/crazy_streamer_toolbox.lua, or None when
        the scripts folder can't be known."""
        scripts = self._folder.scripts(self._program_path())
        return scripts / SCRIPT / f"{SCRIPT}.lua" if scripts is not None else None

    def add_script(self) -> Path:
        """Makes the script's folder and files in Stream Avatars' scripts folder; its settings file (Stream Avatars'
        own, for the script's saved values) is kept when it's there. ValueError without a scripts folder or when
        it isn't there."""
        file = self.script_file()
        if file is None:
            raise ValueError("Stream Avatars' scripts folder isn't known: set its program path above (Program)")
        if not file.parent.parent.is_dir():
            raise ValueError(f"Stream Avatars' scripts folder isn't there: {file.parent.parent}. Has Stream Avatars "
                             "run once on this PC?")
        file.parent.mkdir(exist_ok=True)
        file.write_text(self.script(), encoding="utf-8")
        settings = file.parent / f"{SCRIPT}_settings.json"
        if not settings.is_file():
            settings.write_text("{}", encoding="utf-8")
        return file

    def ours(self) -> bool:
        """Whether the folder has no script yet, or one the toolbox wrote (Add may replace it without asking)."""
        file = self.script_file()
        return file is None or not file.is_file() or \
            StreamAvatarsScript.made_here(file.read_text(encoding="utf-8", errors="replace"))

    def refusal(self, key: str) -> str:
        """Why a script may not connect ("" = it may)."""
        if not self._settings["enabled"]:
            return "Stream Avatars is switched off under Connections → Stream Avatars"
        kept = self._key.read_or_empty()
        if not kept or not hmac.compare_digest(kept.encode(), str(key).encode()):
            return "wrong key: add or copy the script from Connections → Stream Avatars again"
        return ""

    def is_connected(self) -> bool:
        """Whether the script asked something in the last 30 s (its hello comes every 10 s)."""
        return bool(self._heard) and self._clock() - self._heard < QUIET

    def script_written(self) -> bool:
        file = self.script_file()
        return file is not None and file.is_file() and self.ours()

    async def answer(self, question: str, data: dict[str, Any]) -> dict[str, Any]:
        """One question from the script. PermissionError while switched off."""
        if not self._settings["enabled"]:
            raise PermissionError("Stream Avatars is switched off under Connections → Stream Avatars")
        if not self.is_connected():
            self._asked = set()
            log.info("Stream Avatars' script is asking")
        self._heard = self._clock()
        self._set_status(self._now())
        if question not in self._asked:  # each kind once after a quiet time: the log shows it works, no flood
            self._asked.add(question)
            log.info("Stream Avatars asked %s", question)
        return await self._bank.answer(question, data)

    def _now(self) -> ConnectionStatus:
        if not self._settings["enabled"]:
            return ConnectionStatus(ConnectionState.OFF)
        if self.is_connected():
            return ConnectionStatus(ConnectionState.CONNECTED)
        return ConnectionStatus(ConnectionState.CONNECTING, WAITING)

    def add_gui_settings(self) -> None:
        ui.label("Stream Avatars uses the toolbox's points: its shop, duels and payouts read and change the same "
                 "points as the Points page (Tools → Points). Its script asks the toolbox; the status above is "
                 "green while it does.").classes("text-sm opacity-80")
        with ui.row().classes("gap-2"):
            ui.button("Set up step by step", icon="checklist", on_click=StreamAvatarsSetupGuide(self).open) \
                .props("no-caps unelevated")
            ui.button("Write script into the folder", icon="note_add", on_click=self.write_script) \
                .props("no-caps outline") \
                .tooltip(f"Makes {SCRIPT}\\{SCRIPT}.lua in Stream Avatars' scripts folder (and the folder when "
                         "it's missing)")
            ui.button("Copy script to clipboard", icon="content_copy", on_click=self._copy) \
                .props("no-caps outline")
            ui.button("New key", icon="key", on_click=self._renew).props("no-caps outline")
        ui.label("Stream Avatars gives its own currency every few minutes (its Currency Settings): switch that off "
                 "or to 0 when the toolbox gives out the points, or viewers earn twice.").classes("text-xs opacity-60")
        outside_link("Stream Avatars' docs: Bank Controller", DOCS).classes("text-sm")
        ui.label("Not tried inside Stream Avatars yet.").classes("text-xs opacity-60")

    async def write_script(self) -> None:
        file = self.script_file()
        if file is not None and not self.ours():
            size = file.stat().st_size
            with ui.dialog() as dialog, ui.card():
                ui.label(f"Replace {file.name}?").classes("font-semibold")
                ui.label(f"The folder has a script the toolbox didn't write ({size} bytes). Adding replaces it; "
                         "whatever it does now is gone.").classes("text-sm")
                with ui.row().classes("gap-2"):
                    ui.button("Replace", on_click=lambda: dialog.submit(True)).props("no-caps unelevated")
                    ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("no-caps flat")
            if not await dialog:
                return
        try:
            written = self.add_script()
        except (ValueError, OSError) as e:
            ui.notify(str(e), type="negative", multi_line=True)
            return
        ui.notify(f"Script added: {written}. Connect Stream Avatars again to start it.", type="positive",
                  multi_line=True)

    def _copy(self) -> None:
        ui.clipboard.write(self.script())
        ui.notify(f"Script copied to the clipboard (with its key): paste it into {SCRIPT}.lua", type="positive")

    async def _renew(self) -> None:
        with ui.dialog() as dialog, ui.card():
            ui.label("Make a new key?").classes("font-semibold")
            ui.label("The script in Stream Avatars can't connect any more until it has the new key. A script the "
                     "toolbox added to the folder gets it right away.").classes("text-sm")
            with ui.row().classes("gap-2"):
                ui.button("New key", on_click=lambda: dialog.submit(True)).props("no-caps unelevated")
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("no-caps flat")
        if not await dialog:
            return
        self.new_key()
        file = self.script_file()
        if file is not None and file.is_file() and self.ours():
            try:
                self.add_script()
            except (ValueError, OSError) as e:
                ui.notify(f"New key made, but the script couldn't be written: {e}", type="warning", multi_line=True)
                return
            ui.notify("New key made and written into the script: connect Stream Avatars again", type="positive")
        else:
            ui.notify("New key made: copy or add the script again", type="positive")
