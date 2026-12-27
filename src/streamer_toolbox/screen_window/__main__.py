"""The screen window (his 12-27): one widget see-through and click-through over one monitor. The toolbox starts
this (ScreenWindow, SubprocessHelper) and sends the whole state as one JSON line per change; when its input ends
(the toolbox closed it or ended), the window closes."""
import ctypes
import json
import logging
import sys
import threading

log = logging.getLogger("streamer_toolbox.screen_window")


def _states():
    for line in sys.stdin:
        try:
            state = json.loads(line)
        except ValueError:
            log.warning("not a state: %r", line[:80])
            continue
        if isinstance(state, dict):
            yield state


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # real pixels, like the monitor list
    states = _states()
    first = next(states, None)
    if first is None:
        return
    import webview
    from streamer_toolbox.screen_window.see_through_window import SeeThroughWindow
    x, y, width, height = first.get("rect", (0, 0, 800, 600))
    window = webview.create_window("Toolbox screen window", first["url"], x=x, y=y, width=width, height=height,
                                   frameless=True, on_top=True, transparent=True, focus=False, easy_drag=False)
    see_through = SeeThroughWindow(window)

    def follow() -> None:
        see_through.apply(first)
        for state in states:
            see_through.apply(state)
        log.info("the toolbox closed the window")
        see_through.stop()
        window.destroy()

    def started() -> None:
        threading.Thread(target=follow, daemon=True).start()
        threading.Thread(target=see_through.keep_on_top, daemon=True).start()

    webview.start(started)


if __name__ == "__main__":
    main()
