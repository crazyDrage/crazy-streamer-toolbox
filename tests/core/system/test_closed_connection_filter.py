import asyncio
import unittest

from streamer_toolbox.core.system.closed_connection_filter import ClosedConnectionFilter


class TestClosedConnectionFilter(unittest.TestCase):
    """His console 12-12: "ConnectionResetError: [WinError 10054]" tracebacks after a closed connection."""

    def setUp(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.addCleanup(self.loop.close)
        self.seen: list[dict] = []
        self.loop.set_exception_handler(lambda loop, context: self.seen.append(context))
        ClosedConnectionFilter.install(self.loop)

    def test_the_socket_shut_down_after_a_closed_connection_is_left_out(self) -> None:
        self.loop.call_exception_handler({
            "message": "Exception in callback _ProactorBasePipeTransport._call_connection_lost()",
            "exception": ConnectionResetError(10054, "An existing connection was forcibly closed"),
            "handle": "<Handle _ProactorBasePipeTransport._call_connection_lost()>"})
        self.assertEqual([], self.seen)

    def test_every_other_error_is_still_told(self) -> None:
        self.loop.call_exception_handler({"message": "Task exception was never retrieved",
                                          "exception": TimeoutError("the video didn't start")})
        self.loop.call_exception_handler({"message": "elsewhere", "exception": ConnectionResetError(),
                                          "handle": "<Handle something_else()>"})
        self.assertEqual(2, len(self.seen))


if __name__ == "__main__":
    unittest.main()
