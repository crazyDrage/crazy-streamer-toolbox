from streamer_toolbox.core.interfaces.monitor_finder import MonitorFinder
from streamer_toolbox.core.screen.monitor import Monitor


class FakeMonitorFinder(MonitorFinder):
    def __init__(self, monitors: list[Monitor] | None = None) -> None:
        self.found = monitors if monitors is not None else [
            Monitor(r"\\.\DISPLAY1", 0, 0, 2560, 1440, True), Monitor(r"\\.\DISPLAY2", -1920, 357, 1920, 1080)]

    def monitors(self) -> list[Monitor]:
        return list(self.found)
