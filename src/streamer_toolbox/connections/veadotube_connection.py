import asyncio
from collections.abc import Callable
from typing import Any

import websockets
from nicegui import ui

from streamer_toolbox.connections.veadotube.veadotube_actions import VeadotubeActions
from streamer_toolbox.connections.veadotube.veadotube_client import (PUSH_TO_TALK, STATE_CHANGED, VeadotubeClient,
                                                                     frame_of, parse, url)
from streamer_toolbox.connections.veadotube.veadotube_instances import VeadotubeInstances
from streamer_toolbox.connections.websocket.line_connection import LineConnection
from streamer_toolbox.connections.websocket.request_socket import RequestSocket
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.connections import connection_kinds
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.connections.connection_status import ConnectionStatus
from streamer_toolbox.core.connections.setting_field import SettingField
from streamer_toolbox.core.events.event_bus import EventBus
from streamer_toolbox.gui.components.outside_link import outside_link

DOCS = "https://veado.tube/docs/tech/api/"


class VeadotubeConnection(LineConnection):
    """veadotube mini (PNG avatar program): its avatar's states over its websocket. The toolbox switches
    states (boxes in VeadotubeActions) and gets told when the shown state changes (`veadotube.state`, trigger
    "veadotube state changed"), and when push-to-talk (its microphone) goes on or off
    (`veadotube.push_to_talk`).

    Where veadotube listens changes with every start, so it is looked up in the files veadotube keeps about
    its running programs (VeadotubeInstances); an address typed on the tab wins. It keeps trying while
    veadotube isn't running. Off until switched on."""

    id = "veadotube"
    title = "veadotube mini"
    icon = "face_retouching_natural"
    kind = connection_kinds.AVATAR
    program = ("veadotube-mini.exe", "veadotube.exe")  # Start program, Find (his 11-22)
    longest_retry = 30.0  # as before the move onto LineConnection

    def __init__(self, settings: dict[str, Any], events: EventBus, instances: VeadotubeInstances | None = None,
                 connect: Callable[..., Any] = websockets.connect, retry_delay: float = 5.0) -> None:
        self._events = events
        self._instances = instances or VeadotubeInstances()
        self._client = VeadotubeClient(self._changed, self._send_safely, self._talked)
        super().__init__({"address": ""}, settings, connect, retry_delay)

    def fields(self) -> list[SettingField]:
        return [SettingField("address", "Address",
                             hint="leave empty: the running veadotube mini is found by itself. Else like "
                                  "127.0.0.1:2424")]

    def add_gui_settings(self) -> None:
        ui.label("In veadotube mini the websocket server must be on (it is by default). The toolbox shows up "
                 "there as \"streamer-toolbox\".").classes("text-sm opacity-80")
        outside_link("veadotube's page about it", DOCS).classes("text-sm")

    async def test(self, settings: dict[str, Any]) -> ConnectionStatus:
        """Connects once: says whether a veadotube is there. Changes nothing in it."""
        address = str(settings.get("address") or "").strip() or self._instances.address()
        if not address:
            return ConnectionStatus(ConnectionState.ERROR, "no running veadotube mini found")
        socket = None
        try:
            socket = await asyncio.wait_for(self._connect(url(address)), 5)
        except Exception as e:
            return ConnectionStatus(ConnectionState.ERROR, f"can't reach veadotube at {address} "
                                                           f"({str(e) or type(e).__name__})")
        finally:
            if socket is not None:
                await socket.close()
        return ConnectionStatus(ConnectionState.CONNECTED, "", (("Address", address),))

    def add_actions(self, actions: ActionRegistry) -> None:
        VeadotubeActions(self._client).add_to(actions)

    def _address(self) -> str:
        return str(self._settings.get("address") or "").strip() or self._instances.address()

    def _url(self, settings: dict[str, Any]) -> str:
        address = str(settings.get("address") or "").strip() or self._instances.address()
        if not address:
            raise ValueError("no running veadotube mini found")
        return url(address)

    def _write(self, message: dict[str, Any]) -> str:
        return frame_of(message)

    def _read(self, frame: Any) -> dict[str, Any]:
        return parse(frame)

    def _facts(self) -> tuple[tuple[str, str], ...]:
        return (("Address", self._address()),)

    async def _opened(self, line: RequestSocket) -> None:
        await self._client.opened(line)

    async def _message(self, message: dict[str, Any]) -> None:
        await self._client.handle(message)

    async def _changed(self, data: dict[str, Any]) -> None:
        self._events.publish(STATE_CHANGED, data)

    async def _talked(self, on: bool) -> None:
        self._events.publish(PUSH_TO_TALK, {"on": on, "state": "on" if on else "off"})
