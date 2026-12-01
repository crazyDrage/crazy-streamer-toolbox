from streamer_toolbox.core.app_version import APP_VERSION
from streamer_toolbox.core.events.event_bus import EventBus

STARTED = "toolbox.started"


class ToolboxStarted:
    """The trigger "Toolbox started" (his 12-01: "we need to add a box `on startup` for a trigger"): once, as the
    last step of the toolbox's start (StartOnce: after the login when there is one), when the connections have
    started connecting. A connection may not be connected yet: "Status change" is for that."""

    def __init__(self, events: EventBus) -> None:
        self._events = events

    def fire(self) -> None:
        self._events.publish(STARTED, {"version": APP_VERSION})
