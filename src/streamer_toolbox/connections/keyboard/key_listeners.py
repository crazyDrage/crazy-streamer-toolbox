from collections.abc import Callable

from streamer_toolbox.core.interfaces.key_listener import KeyListener


class KeyListeners(KeyListener):
    """Several listeners as one: the keyboard and the mouse buttons both start Key triggers. One that can't start
    (e.g. pynput missing) still stops the others from being left half started: its error goes on up."""

    def __init__(self, *listeners: KeyListener) -> None:
        self._listeners = listeners

    def start(self, on_key: Callable[[str], None]) -> None:
        try:
            for listener in self._listeners:
                listener.start(on_key)
        except Exception:
            self.stop()
            raise

    def stop(self) -> None:
        for listener in self._listeners:
            listener.stop()
