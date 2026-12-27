import sys


class FineTimer:
    """While an animation runs on Windows: asks for the 1 ms timer, so a wait of 1/60 s is about that long and not
    Windows' usual 15.6 ms steps (a test on his OBS gave 32 updates a second without it, 56 with it). Given back
    when the last animation ends, so nothing changes while none runs. Linux and macOS wait finely already."""

    def __init__(self) -> None:
        self._held = 0

    def hold(self) -> None:
        if self._held == 0 and sys.platform == "win32":
            import ctypes
            ctypes.windll.winmm.timeBeginPeriod(1)
        self._held += 1

    def release(self) -> None:
        if self._held == 0:
            return
        self._held -= 1
        if self._held == 0 and sys.platform == "win32":
            import ctypes
            ctypes.windll.winmm.timeEndPeriod(1)
