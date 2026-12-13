import asyncio
from typing import Any


class ClosedConnectionFilter:
    """Leaves out one known, harmless Windows asyncio message (his console 12-12): when the other side has already
    closed a connection (a browser tab, OBS, a program), the Proactor loop's clean-up still tries to shut the
    socket and logs "ConnectionResetError: [WinError 10054]" with a whole traceback, though nothing went wrong.
    Every other error is logged as before. On Linux the message doesn't come, so this changes nothing there."""

    @staticmethod
    def install(loop: asyncio.AbstractEventLoop) -> None:
        before = loop.get_exception_handler()

        def handle(loop: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
            if ClosedConnectionFilter.harmless(context):
                return
            if before is not None:
                before(loop, context)
            else:
                loop.default_exception_handler(context)

        loop.set_exception_handler(handle)

    @staticmethod
    def harmless(context: dict[str, Any]) -> bool:
        """The socket shut-down after the other side closed: nothing to tell."""
        error = context.get("exception")
        return isinstance(error, (ConnectionResetError, ConnectionAbortedError)) \
            and "_call_connection_lost" in repr(context.get("handle", ""))
