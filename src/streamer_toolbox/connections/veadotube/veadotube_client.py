import asyncio
import json
import logging
import secrets
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote

from streamer_toolbox.connections.websocket.request_socket import RequestSocket

CLIENT_NAME = "streamer-toolbox"  # veadotube refuses a client without a name
STATE_CHANGED = "veadotube.state"
PUSH_TO_TALK = "veadotube.push_to_talk"
NODES_TIMEOUT = 5.0  # seconds veadotube gets to list its nodes after a connect
log = logging.getLogger(__name__)


class VeadotubeClient:
    """veadotube mini's websocket (veado.tube/docs/tech/api): `ws://<address>?n=<client name>`, every message
    is `nodes: {json}`. The avatar's states are a node of type "stateEvents" (id "mini"); a message to it is
    {"event": "payload", "type": "stateEvents", "id": <node>, "payload": {...}} with the payload events list
    (→ "states": [{"id", "name"}]), peek (→ "state": <id>), set / push / pop / toggle (+ "state") and listen.

    The line itself is VeadotubeConnection's (a LineConnection). After each connect `opened` asks for the nodes,
    then the states and the state shown now, and listens; `handle` gets what veadotube says. on_change gets
    {"state", "state_id", "previous"} each time the shown state becomes another one. Boxes send through
    `send_safely` (a failed send opens the line again and goes once more). A listening client is told a change
    as a `peek` payload (seen on the real veadotube mini 2.2, 11-23; the docs don't show it); any payload
    carrying a "state" is taken as the state shown now.

    Push-to-talk (his round 75: "Is there no trigger for the mic active change?"): veadotube mini's only other
    node, a boolean "push-to-talk" that switches its microphone on and off (there is no node for the mic's
    level or for talking). Listened to like the states: on_push_to_talk(on) each time it changes; get / set /
    toggle with push_to_talk(). Seen on the real 2.2 (11-23): until push-to-talk was used once it has no value
    and doesn't answer `get`, and a toggle from there gives true, so no answer counts as off. A second node list
    sent after the `get` tells when an answer would have come."""

    def __init__(self, on_change: Callable[[dict[str, Any]], Awaitable[None]],
                 send_safely: Callable[[Callable[[], Awaitable[None]]], Awaitable[None]],
                 on_push_to_talk: Callable[[bool], Awaitable[None]] | None = None) -> None:
        self._on_push_to_talk = on_push_to_talk
        self._on_change = on_change
        self._send_safely = send_safely
        self._line: RequestSocket | None = None
        self._node = ""                    # kept while the line reopens, so a box's send isn't taken as a failure
        self._entries: list[dict[str, Any]] = []
        self._nodes = asyncio.Event()
        self._synced = asyncio.Event()     # the node list sent after push-to-talk's `get` came back
        self._states: dict[str, str] = {}  # id → name
        self._current = ""                 # id
        self._listed = asyncio.Event()
        self._talk_node = ""               # the push-to-talk node's id ("" when veadotube has none)
        self._talk: bool | None = None     # push-to-talk now (None before veadotube said)

    @property
    def states(self) -> dict[str, str]:
        """The avatar's states as veadotube listed them last: id → name."""
        return dict(self._states)

    @property
    def current(self) -> str:
        """The name of the state shown now ("" before veadotube said)."""
        return self._states.get(self._current, self._current)

    async def opened(self, line: RequestSocket) -> None:
        """After each connect: finds the nodes, asks what is shown and listens. ConnectionError = try again."""
        self._line, self._talk = line, None
        self._nodes.clear()
        self._synced.clear()
        await line.send({"event": "list"})
        await self._answered(self._nodes)
        node = next((e for e in self._entries if e.get("type") == "stateEvents"), None)
        if node is None:
            raise ConnectionError("this veadotube has no avatar states to switch")
        self._node = str(node.get("id") or "")
        talk = next((e for e in self._entries if e.get("type") == "boolean"
                     and str(e.get("name") or "").casefold() == "push-to-talk"), None)
        self._talk_node = str(talk.get("id") or "") if talk else ""
        await line.send(self._to_avatar({"event": "list"}))
        await line.send(self._to_avatar({"event": "listen", "token": secrets.token_hex(4)}))
        await line.send(self._to_avatar({"event": "peek"}))
        if self._talk_node:
            await line.send(self._to_talk({"event": "listen"}))
            await line.send(self._to_talk({"event": "get"}))
            await line.send({"event": "list"})
            await self._answered(self._synced)
            if self._talk is None:
                self._talk = False

    @staticmethod
    async def _answered(answer: asyncio.Event) -> None:
        try:
            await asyncio.wait_for(answer.wait(), NODES_TIMEOUT)
        except TimeoutError:
            raise ConnectionError("veadotube didn't list its nodes") from None

    @property
    def talk(self) -> bool | None:
        """Push-to-talk on (the microphone active) or off; None before veadotube said or while it is away."""
        return self._talk if self._line is not None and self._line.connected else None

    async def push_to_talk(self, event: str, value: bool | None = None) -> None:
        """get, set (with value) or toggle push-to-talk. ConnectionError while veadotube isn't connected or has
        no push-to-talk."""
        if self._line is not None and self._line.connected and self._node and not self._talk_node:
            raise ConnectionError("this veadotube has no push-to-talk")  # no line trouble: nothing to reopen
        payload = {"event": event, **({"value": bool(value)} if event == "set" else {})}

        async def send() -> None:
            if self._line is None or not self._talk_node:
                raise ConnectionError("veadotube mini is not connected")
            await self._line.send(self._to_talk(payload))

        await self._send_safely(send)

    async def refresh(self, timeout: float = 3.0) -> dict[str, str]:
        """Asks veadotube for its states again (the avatar may have been changed) and gives them."""
        self._listed.clear()
        await self.tell("list")
        try:
            await asyncio.wait_for(self._listed.wait(), timeout)
        except TimeoutError:
            pass
        return self.states

    async def tell(self, event: str, state_id: str = "") -> None:
        """One payload event to the avatar's node: list, peek, set, push, pop, toggle (the last four with a
        state's id). ConnectionError while veadotube isn't connected."""
        payload = {"event": event, **({"state": state_id} if state_id else {})}

        async def send() -> None:
            if self._line is None or not self._node:
                raise ConnectionError("veadotube mini is not connected")
            await self._line.send(self._to_avatar(payload))

        await self._send_safely(send)

    def _to_avatar(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {"event": "payload", "type": "stateEvents", "id": self._node, "payload": payload}

    def _to_talk(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {"event": "payload", "type": "boolean", "id": self._talk_node, "payload": payload}

    async def handle(self, message: dict[str, Any]) -> None:
        """One message veadotube sent."""
        if message.get("event") == "list":
            if self._nodes.is_set():
                self._synced.set()
            else:
                self._entries = message.get("entries") or []
                self._nodes.set()
        elif message.get("event") == "payload" and message.get("type") == "stateEvents":
            payload = message.get("payload") or {}
            if payload.get("event") == "list":
                self._states = {str(s.get("id")): str(s.get("name") or s.get("id"))
                                for s in payload.get("states") or [] if isinstance(s, dict)}
                self._listed.set()
            elif isinstance(payload.get("state"), str) and payload.get("event") != "thumb":
                await self._shown(payload["state"])
        elif message.get("event") == "payload" and message.get("type") == "boolean" and                 str(message.get("id") or "") == self._talk_node and self._talk_node:
            value = message.get("payload")
            if isinstance(value, dict):  # an answer that carries its value inside, or none at all ({})
                value = value.get("value")
            if isinstance(value, (bool, int)):
                await self._talked(bool(value))

    async def _talked(self, on: bool) -> None:
        previous, self._talk = self._talk, on
        if previous is not None and previous != on and self._on_push_to_talk is not None:
            try:
                await self._on_push_to_talk(on)
            except Exception:
                log.exception("veadotube: a push-to-talk change could not be handled")

    async def _shown(self, state_id: str) -> None:
        previous, self._current = self._current, state_id
        if previous and previous != state_id:
            try:
                await self._on_change({"state": self.current, "state_id": state_id,
                                       "previous": self._states.get(previous, previous)})
            except Exception:
                log.exception("veadotube: a state change could not be handled")


def url(address: str) -> str:
    """The websocket address with the client's name, from "127.0.0.1:2424" or a full ws:// address."""
    address = address.strip()
    if "://" not in address:
        address = "ws://" + address
    return address + ("&" if "?" in address else "?") + "n=" + quote(CLIENT_NAME)


def frame_of(message: dict[str, Any]) -> str:
    """A message as the `nodes: {json}` frame veadotube reads."""
    return "nodes: " + json.dumps(message)


def parse(frame: Any) -> dict[str, Any]:
    """A `nodes: {json}` frame's JSON; {} for another channel or anything unreadable."""
    text = frame.decode("utf-8", "replace") if isinstance(frame, (bytes, bytearray)) else str(frame)
    channel, colon, body = text.partition(":")
    if not colon or channel.strip() != "nodes":
        return {}
    try:
        message = json.loads(body.strip().strip("\x00"))
    except ValueError:
        return {}
    return message if isinstance(message, dict) else {}
