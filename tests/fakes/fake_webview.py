from tests.fakes.fake_webview_window import FakeWebviewWindow


class FakeWebview:
    """Stands in for the pywebview module: create_window gives a FakeWebviewWindow (the first one is `window`,
    later ones are in `extra`), start runs the work at once (on this thread) and keeps what it was given."""

    def __init__(self) -> None:
        self.window = FakeWebviewWindow()
        self.settings: dict = {}
        self.started: dict = {}
        self.window_options: dict = {}
        self.extra: list[FakeWebviewWindow] = []

    def create_window(self, title: str, *args, **options) -> FakeWebviewWindow:
        if "title" in self.started:  # a window opened after the toolbox's own
            window = FakeWebviewWindow()
            window.url = options.get("url") or (args[0] if args else "")
            self.extra.append(window)
            return window
        self.started["title"] = title
        self.window_options = options
        return self.window

    def start(self, work, **options) -> None:
        self.started.update(options)
        work()
