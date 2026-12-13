from tests.fakes.fake_webview_window import FakeWebviewWindow


class FakeWebview:
    """Stands in for the pywebview module: create_window gives a FakeWebviewWindow, start runs the work at once
    (on this thread) and keeps what it was given."""

    def __init__(self) -> None:
        self.window = FakeWebviewWindow()
        self.settings: dict = {}
        self.started: dict = {}

    def create_window(self, title: str, **options) -> FakeWebviewWindow:
        self.started["title"] = title
        return self.window

    def start(self, work, **options) -> None:
        self.started.update(options)
        work()
