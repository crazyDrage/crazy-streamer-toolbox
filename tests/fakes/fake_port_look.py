from streamer_toolbox.connections.websocket.port_look import PortLook


class FakePortLook(PortLook):
    """A look that fails with `fails_with` (None: the program is there), and counts how often it was asked."""

    def __init__(self) -> None:
        super().__init__()
        self.fails_with: Exception | None = None
        self.urls: list[str] = []

    async def look(self, url: str) -> None:
        self.urls.append(url)
        if self.fails_with is not None:
            raise self.fails_with
