from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.connections.connection_status import ConnectionStatus
from streamer_toolbox.core.connections.setting_field import SettingField
from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.interfaces.message_inbox import MessageInbox


class Connection(ABC):
    """A service the toolbox talks to (OBS, SAMMI, Mix It Up, Twitch...). Each gets its own tab under Connections.

    Settings live in the [<id>] table of toolbox.toml. "enabled" is always one of them and defaults to false:
    a connection is off until the streamer presses Connect or switches it on; enabled connections start when
    the toolbox starts.
    """

    id: str      # toml table name and tab id, e.g. "obs"
    title: str   # tab text
    icon: str    # Material icon name
    # what sort of thing it talks to: its group under Connections → sort by Type (core/connections/
    # connection_kinds.py: platform, avatar, ...; a word of its own makes its own group)
    kind: str = "other"
    # its program's file names on the PC ("obs64.exe"): its tab gets Program (path, Find, Start) and the Start
    # program box offers it (his 11-22). (): a web service, nothing to start
    program: tuple[str, ...] = ()

    @abstractmethod
    def fields(self) -> list[SettingField]:
        """The inputs its tab shows (besides the on/off switch)."""

    @property
    @abstractmethod
    def settings(self) -> dict[str, Any]:
        """Current settings, including "enabled"."""

    @abstractmethod
    def configure(self, settings: dict[str, Any]) -> None:
        """Take new settings. Doesn't connect; the manager calls stop/start around it."""

    @property
    @abstractmethod
    def status(self) -> ConnectionStatus:
        ...

    @abstractmethod
    async def start(self) -> None:
        """Connect with the current settings. Never raises: a failure ends up in status."""

    @abstractmethod
    async def stop(self) -> None:
        ...

    @abstractmethod
    async def test(self, settings: dict[str, Any]) -> ConnectionStatus:
        """Try these settings without keeping the connection or changing the current one. Read-only."""

    async def keep_alive(self) -> None:
        """Called every few seconds while switched on: connect again if the service came (back) up. Never raises."""

    def boxes(self) -> list[Box]:
        """Its boxes, one Box class each (they fail with a clear error while it's not connected). Their names
        get the connection's id in front ("set_color" → "example.set_color")."""
        return []

    def add_actions(self, actions: ActionRegistry) -> None:
        """The older way to give its boxes: register them on the registry yourself (the built-in connections
        still do). New code gives them through boxes()."""

    def default_flows(self) -> Path | None:
        """A file of ready-made flows for it (the format of Flows → Export folder, `*.flows.toml`): its tab's
        "Add default flows" puts them into the folder the file names, switched off. None: it has none."""
        return None

    def default_widgets(self) -> Path | None:
        """A folder of ready-made widgets for it (a widget folder each, as in config/widgets, plus an about.txt
        line): the same window as "Add default flows" offers them. None: it has none."""
        return None

    def settings_file(self) -> str:
        """A file that fills its fields, in words for the tab (e.g. "the JSON file Google gives for the
        client"): its tab gets an upload that puts fields_from_file() into the fields; Connect still tests and
        saves them. "": it has none."""
        return ""

    def fields_from_file(self, data: bytes) -> dict[str, str]:
        """The field values (key → value) in such a file. ValueError with words for the streamer when the file
        isn't one."""
        raise ValueError(f"{self.title} fills nothing from a file")

    def event_types(self) -> tuple[str, ...]:
        """The default event types (Overlay → Events) its events fill: "Add default flows" adds them with their
        own flows too (his 11-14). (): none."""
        return ()

    def account_choice(self) -> tuple[Callable[[], bool], Callable[[], list[str]]] | None:
        """For a connection with several accounts (his plan of 2026-11-05): (is its Multiple accounts switch on,
        the accounts' names). Its boxes then get an Account field (ActionRegistry.accounts_for) and run as that
        account (current_account.ACCOUNT, "" = its main one). None: one account only."""
        return None

    def listening_accounts(self) -> list[str]:
        """The accounts whose events come in now (each event says it as "account"). With more than one, its
        triggers get an Account select (one or more; his answer 120). Empty: one account only."""
        return []

    def inbox(self) -> MessageInbox | None:
        """Where its program's messages come in (ws://<toolbox>/connections/<id>/in/<type>?key=...), or None:
        it takes none (most connections only connect out)."""
        return None

    def add_gui_settings(self) -> None:
        """Extra NiceGUI content under the standard fields on its tab (e.g. OBS fit targets, the SAMMI deck)."""
