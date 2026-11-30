import asyncio
import json
import logging
import secrets
from collections.abc import Awaitable, Callable
from typing import Any

import websockets

from streamer_toolbox.connections.websocket.answer_lost_error import AnswerLostError

log = logging.getLogger(__name__)


class RequestSocket:
    """One websocket that stays open and talks JSON: requests that get an answer, and messages the program
    sends by itself. What the local programs with a websocket API have in common (Streamer.bot, T.I.T.S.,
    Voicemod, ...) and the services that only tell (Lumia Stream, Pulsoid, HypeRate).

    A request gets an id under `id_key`; the message whose `reply_id` is that id is its answer, every other
    message goes to on_message. After each connect on_open(self) runs (log in, subscribe; it may use
    request); once it is through, on_state gets "connected". A PermissionError from on_open (a refused key)
    stops it for good. A line that was up and drops is opened again once at once (after `again_after`
    seconds), without telling on_state: a self repair (his 11-22). Only when that fails is the error told, and
    then it is tried again, slower each time. `beat` = (seconds, message) is sent
    again and again while connected, for servers that drop a quiet client (a text message goes as it is, not
    as JSON: Fansly wants a plain "p"). `hide` takes secrets out of a
    text before it is shown. `write` and `read` turn a message into a frame and back, for a program that wraps
    its JSON (veadotube: `nodes: {json}`). `longest_retry` = the most seconds between two tries."""

    def __init__(self, name: str, url: Callable[[], str],
                 on_message: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
                 on_open: Callable[["RequestSocket"], Awaitable[None]] | None = None,
                 on_state: Callable[[str], None] = lambda text: None, id_key: str = "id",
                 reply_id: Callable[[dict[str, Any]], Any] | None = None,
                 connect: Callable[..., Any] = websockets.connect, retry_delay: float = 5.0,
                 timeout: float = 5.0, beat: tuple[float, dict[str, Any] | str] | None = None,
                 hide: Callable[[str], str] = lambda text: text, again_after: float = 0.5,
                 write: Callable[[dict[str, Any]], str] = lambda message: json.dumps(message, ensure_ascii=False),
                 read: Callable[[Any], Any] = json.loads, longest_retry: float = 60.0) -> None:
        self._write = write
        self._read = read
        self._longest_retry = longest_retry
        self._name = name
        self._url = url
        self._on_message = on_message
        self._on_open = on_open
        self._on_state = on_state
        self._id_key = id_key
        self._reply_id = reply_id or (lambda message: message.get(id_key))
        self._connect = connect
        self._retry_delay = retry_delay
        self._timeout = timeout
        self._beat = beat
        self._hide = hide
        self._socket: Any = None
        self._waiting: dict[str, asyncio.Future] = {}
        self._failed: Exception | None = None
        self._delay = retry_delay
        self._again_after = again_after
        self._up = False  # told "connected" and not closed since
        self._settled = asyncio.Event()  # set once a connect is through or its error was told
        self._said = ""  # the reason told once at the longest wait; the same one again goes to debug only

    @property
    def connected(self) -> bool:
        return self._socket is not None

    async def run(self) -> None:
        """Runs until cancelled, or until the program refuses the key."""
        self._delay = self._retry_delay
        while True:
            opener = None
            try:
                self._failed = None
                self._socket = await asyncio.wait_for(self._connect(self._url()), self._timeout)
                opener = asyncio.create_task(self._opened())
                async for frame in self._socket:
                    await self._handle(frame)
                raise self._failed or ConnectionError(f"{self._name} closed the line")
            except asyncio.CancelledError:
                await self._close(opener)
                raise
            except PermissionError as e:
                self._on_state(self._hide(str(e)))
                self._settled.set()
                await self._close(opener)
                return
            except Exception as e:
                reason = self._hide(str(e) or type(e).__name__)
                if self._up:
                    log.info("%s: %s; connecting again at once", self._name, reason)
                    await self._close(opener)
                    await asyncio.sleep(self._again_after)
                    continue
                self._log_retry(reason)
                self._on_state(f"{reason}; trying again in {self._delay:.0f} s")
                self._settled.set()
                await self._close(opener)
                await asyncio.sleep(self._delay)
                self._delay = min(self._delay * 2, self._longest_retry)

    async def request(self, message: dict[str, Any], timeout: float | None = None) -> dict[str, Any]:
        """Sends `message` with a fresh id and gives the answer. ConnectionError while the line is down,
        AnswerLostError when it closes before the answer, TimeoutError when no answer comes."""
        if self._socket is None:
            raise ConnectionError(f"{self._name} is not connected")
        key = secrets.token_hex(6)
        future: asyncio.Future = asyncio.get_running_loop().create_future()
        self._waiting[key] = future
        try:
            await self._socket.send(self._write({**message, self._id_key: key}))
            return await asyncio.wait_for(future, timeout or self._timeout)
        except TimeoutError:
            raise TimeoutError(f"{self._name} didn't answer") from None
        finally:
            self._waiting.pop(key, None)

    async def send(self, message: dict[str, Any]) -> None:
        """Sends `message` as it is, for things that get no answer. ConnectionError while the line is down."""
        if self._socket is None:
            raise ConnectionError(f"{self._name} is not connected")
        await self._socket.send(self._write(message))

    async def reopen(self) -> None:
        """Opens the line again now (a line that may be dead is closed first) and waits until it is through.
        ConnectionError when it doesn't come back."""
        self._settled.clear()
        if self._socket is not None:
            await self._socket.close()
        try:
            await asyncio.wait_for(self._settled.wait(), self._again_after + 2 * self._timeout)
        except TimeoutError:
            raise ConnectionError(f"{self._name} didn't come back") from None
        if not self._up:
            raise ConnectionError(f"{self._name} is not connected")

    def _log_retry(self, reason: str) -> None:
        """A program that is off keeps failing the same way once a minute (his log, 11-28: T.I.T.S. wrote two
        lines a minute all evening): at the longest wait the same reason is told once, then only on debug."""
        if self._delay < self._longest_retry:
            self._said = ""
            log.info("%s: %s; trying again in %.0f s", self._name, reason, self._delay)
        elif reason != self._said:
            self._said = reason
            log.info("%s: %s; trying again every %.0f s (not written again until that changes)", self._name,
                     reason, self._delay)
        else:
            log.debug("%s: %s; trying again in %.0f s", self._name, reason, self._delay)

    async def _opened(self) -> None:
        try:
            if self._on_open is not None:
                await self._on_open(self)
        except Exception as e:  # the reading loop above tells it and decides whether to try again
            self._failed = e
            await self._socket.close()
            return
        self._delay = self._retry_delay
        self._said = ""
        self._up = True
        self._on_state("connected")
        self._settled.set()
        while self._beat is not None:
            await asyncio.sleep(self._beat[0])
            if isinstance(self._beat[1], str):
                await self._socket.send(self._beat[1])
            else:
                await self.send(self._beat[1])

    async def _close(self, opener: asyncio.Task | None) -> None:
        socket, self._socket = self._socket, None
        self._up = False
        if opener is not None:
            opener.cancel()
            await asyncio.gather(opener, return_exceptions=True)
        for future in self._waiting.values():
            if not future.done():
                future.set_exception(AnswerLostError(f"{self._name} closed the line before it answered"))
        if socket is not None:
            await socket.close()

    async def _handle(self, frame: Any) -> None:
        try:
            message = self._read(frame)
        except (ValueError, TypeError):
            return
        if not isinstance(message, dict):
            return
        waiting = self._waiting.get(str(self._reply_id(message) or ""))
        if waiting is not None:
            if not waiting.done():
                waiting.set_result(message)
        elif self._on_message is not None:
            try:
                await self._on_message(message)
            except Exception:
                log.exception("%s: a message could not be handled", self._name)
