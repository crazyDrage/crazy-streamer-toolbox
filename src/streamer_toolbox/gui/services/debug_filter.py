import re
from collections.abc import MutableMapping
from typing import Any

from streamer_toolbox.gui.services.message_entry import MessageEntry

KEY = "debug_filter"  # in `choice`: {"kinds": [...], "sources": [...], "similar": [...]}, each what is hidden
# the kinds he can hide, by what the Debug list shows them as ("ongoing" goes with the messages)
KINDS = {"run": "Flow runs", "info": "Messages", "positive": "Done", "warning": "Warnings", "negative": "Errors"}
OWN = "Toolbox messages"  # the source of a line that isn't a run (a message of the toolbox's own)


class DebugFilter:
    """What the Debug list hides (his 12-16: "add a filter for the type of message and the source. Like, hide
    everything similar. That should make the heart rate message filterable"): types (KINDS), sources (who ran
    it: "heartrate", "GUI" ...; OWN for messages) and lines like one he picked (similar: the same source and
    flow, or for a message the same text apart from its numbers). The list shows every one of them, with how many
    lines they hide, so nothing is hidden where he can't see it.

    `choice` keeps it (the GUI's general storage), so it stays over page switches and restarts. `version` bumps
    on every change, so open lists know to draw again."""

    def __init__(self, choice: MutableMapping[str, Any]) -> None:
        self._choice = choice
        self.version = 0

    @staticmethod
    def kind_of(entry: MessageEntry) -> str:
        return "info" if entry.kind not in KINDS else entry.kind

    @staticmethod
    def source_of(entry: MessageEntry) -> str:
        return entry.source or OWN

    @staticmethod
    def similar_of(entry: MessageEntry) -> str:
        if entry.action:
            return f"{entry.source} · {entry.action}"
        first = entry.text.split("\n", 1)[0]
        return re.sub(r"\d+", "#", first)

    def shows(self, entry: MessageEntry) -> bool:
        return (self.kind_of(entry) not in self.kinds() and self.source_of(entry) not in self.sources()
                and self.similar_of(entry) not in self.similar())

    def kinds(self) -> list[str]:
        return self._list("kinds")

    def sources(self) -> list[str]:
        return self._list("sources")

    def similar(self) -> list[str]:
        return self._list("similar")

    def hide(self, part: str, value: str) -> None:
        """part: "kinds", "sources" or "similar"."""
        if value not in self._list(part):
            self._set(part, self._list(part) + [value])

    def show(self, part: str, value: str) -> None:
        self._set(part, [v for v in self._list(part) if v != value])

    def show_all(self) -> None:
        self._choice[KEY] = {}
        self.version += 1

    def _list(self, part: str) -> list[str]:
        saved = self._choice.get(KEY)
        values = saved.get(part) if isinstance(saved, dict) else None
        return [str(v) for v in values] if isinstance(values, list) else []

    def _set(self, part: str, values: list[str]) -> None:
        if part not in ("kinds", "sources", "similar"):
            raise ValueError(f"part must be kinds, sources or similar, not {part!r}")
        saved = self._choice.get(KEY)
        saved = dict(saved) if isinstance(saved, dict) else {}
        saved[part] = values
        self._choice[KEY] = saved  # a new dict, so the storage notices and writes it
        self.version += 1
