from types import SimpleNamespace


class FakeWebviewWindow:
    """Stands in for a pywebview window: what was done to it, and its closing handlers (close() is his X)."""

    def __init__(self) -> None:
        self.done: list[str] = []
        self.handlers: list = []
        self.events = SimpleNamespace(closing=self)  # window.events.closing += handler: __iadd__ below
        self.url = ""

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self

    def close(self) -> bool:
        """His X: True when the window may close."""
        return all(handler() is not False for handler in self.handlers)

    def load_url(self, url: str) -> None:
        self.url = url
        self.done.append("load")

    def show(self) -> None:
        self.done.append("show")

    def restore(self) -> None:
        self.done.append("restore")

    def hide(self) -> None:
        self.done.append("hide")

    def minimize(self) -> None:
        self.done.append("minimize")

    def destroy(self) -> None:
        self.done.append("destroy")
