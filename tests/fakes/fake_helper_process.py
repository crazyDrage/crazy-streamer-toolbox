from streamer_toolbox.core.interfaces.helper_process import HelperProcess


class FakeHelperProcess(HelperProcess):
    """Keeps the lines it was sent; starts unless told it can't."""

    def __init__(self, can_start: bool = True) -> None:
        self.can_start = can_start
        self.lines: list[str] = []
        self.starts = 0
        self._running = False

    def start(self) -> None:
        if self.can_start and not self._running:
            self.starts += 1
            self._running = True

    def send(self, line: str) -> bool:
        if not self._running:
            return False
        self.lines.append(line)
        return True

    def running(self) -> bool:
        return self._running

    def stop(self) -> None:
        self._running = False
