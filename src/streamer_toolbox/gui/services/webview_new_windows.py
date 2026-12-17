import logging
from collections.abc import Callable

log = logging.getLogger(__name__)


def catch_new_windows(decide: Callable[[str], bool]) -> None:
    """A page asking for a new window (a middle click, a link that opens a new tab) asks `decide` first: True =
    it opened the address itself (a toolbox page in a toolbox window, his 12-13: "middle mouse click will not open
    a new window. It will open a website now"). Else pywebview does what it does: the default browser.

    pywebview has no setting for it, so its WebView2 handler (EdgeChrome.on_new_window_request) is wrapped. Only
    on Windows; elsewhere the toolbox has the Edge app window, which opens new windows itself."""
    try:
        from webview.platforms import edgechromium
    except Exception as error:  # no WebView2 here (Linux): nothing to wrap
        log.debug("new windows stay pywebview's: %s", error)
        return
    original = edgechromium.EdgeChrome.on_new_window_request
    if getattr(original, "caught", False):
        return

    def on_new_window_request(self, sender, args) -> None:
        if decide(str(args.get_Uri())):
            args.set_Handled(True)
            return
        original(self, sender, args)

    on_new_window_request.caught = True
    edgechromium.EdgeChrome.on_new_window_request = on_new_window_request
