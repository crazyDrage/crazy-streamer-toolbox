import json
from dataclasses import replace
from collections.abc import Callable
from pathlib import Path

from streamer_toolbox.core.event_types.default_event_types import DEFAULTS
from streamer_toolbox.core.event_types.event_type import EventType, check_event_name
from streamer_toolbox.core.event_types.event_value import EventValue
from streamer_toolbox.core.files.write_whole import write_whole


class EventTypeStore:
    """Overlay → Events' list in config/event_types.json, in his order (his round 78). The default types
    (default_event_types.DEFAULTS) are added once each, hidden: one he deleted stays gone, one a later version
    brings is added then (`defaults_added` remembers which came already). `flows_made`: the types whose own flow
    the toolbox made once (EventFlows): one he deleted isn't made again. on_change() after every change."""

    def __init__(self, path: Path) -> None:
        self._path = path
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        self.on_change: Callable[[], None] | None = None
        self._types = {t.name: t for t in (EventType.from_dict(d) for d in data.get("types", ())
                                           if isinstance(d, dict) and d.get("name"))}
        self._defaults_added = [str(n) for n in data.get("defaults_added", ())]
        self._flows_made = [str(n) for n in data.get("flows_made", ())]
        new = [t for t in DEFAULTS if t.name not in self._defaults_added]
        for default in new:
            self._defaults_added.append(default.name)
            self._types.setdefault(default.name, default)
        if new:
            self._write()

    def add_other_names(self, event: str, names: tuple[str, ...]) -> list[str]:
        """Other names a default type got after it shipped, added to the type he has if it still came with the
        toolbox (a settings upgrade does this once, so a name he takes away later stays away); the names added."""
        kind = self._types.get(event)
        if kind is None or not kind.default:
            return []
        added = [name for name in names if name not in kind.also_known_as]
        if added:
            self._types[event] = replace(kind, also_known_as=(*kind.also_known_as, *added))
            self._write()
        return added

    def add_values(self, event: str, values: tuple[EventValue, ...]) -> list[str]:
        """Values a default type got after it shipped, added at the end of the type he has if it still came with
        the toolbox (a settings upgrade does this once, so a value he takes away later stays away); the names of
        the values added."""
        kind = self._types.get(event)
        if kind is None or not kind.default:
            return []
        there = {value.name for value in kind.values}
        added = tuple(value for value in values if value.name not in there)
        if added:
            self._types[event] = replace(kind, values=(*kind.values, *added))
            self._write()
        return [value.name for value in added]

    def remove_values(self, event: str, names: tuple[str, ...]) -> list[str]:
        """Values a default type dropped after it shipped, taken out of the type he has if it still came with the
        toolbox (a settings upgrade does this once); the names taken out."""
        kind = self._types.get(event)
        if kind is None or not kind.default:
            return []
        gone = [value.name for value in kind.values if value.name in names]
        if gone:
            self._types[event] = replace(kind, values=tuple(v for v in kind.values if v.name not in names))
            self._write()
        return gone

    def replace_default(self, old: str, new: str) -> bool:
        """A default type the toolbox renamed (settings version 15: cheer → donation): the old one, if it is
        still the toolbox's, becomes the new default in its place, shown or hidden as it was (the new one this
        start added hidden goes). False when there was nothing to do (no old one, or one he made himself)."""
        kind = self._types.get(old)
        default = next((t for t in DEFAULTS if t.name == new), None)
        if kind is None or not kind.default or default is None:
            return False
        self._types.pop(new, None)
        self._types = {(new if n == old else n): (replace(default, hidden=kind.hidden) if n == old else t)
                       for n, t in self._types.items()}
        self._flows_made = [new if n == old else n for n in self._flows_made]
        self._write()
        return True

    def all(self) -> list[EventType]:
        return list(self._types.values())

    def get(self, name: str) -> EventType | None:
        return self._types.get(name)

    def known_as(self, name: str) -> list[EventType]:
        """The types other programs' code hears as this name (subscriber-latest: sub, resub and gift)."""
        return [t for t in self._types.values() if t.known_as(name)]

    def show(self, name: str) -> None:
        """Something uses it now: out of hiding (his round 78: the defaults are hidden until used)."""
        found = self._types.get(name)
        if found is not None and found.hidden:
            self.save(name, replace(found, hidden=False))

    def restore_default(self, name: str) -> EventType | None:
        """A type that comes with the toolbox, back (shown) if he deleted it: a connection's "Add default flows"
        brings its events (his 11-14). The type there is left as it is. None: no such default type."""
        default = next((t for t in DEFAULTS if t.name == name), None)
        if default is None:
            return None
        if name not in self._types:
            self._types[name] = replace(default, hidden=False)
            self._write()
        return self._types[name]

    def flow_made(self, name: str) -> bool:
        return name in self._flows_made

    def mark_flow_made(self, name: str) -> None:
        if name not in self._flows_made:
            self._flows_made.append(name)
            self._write()

    def add(self, name: str = "event", values: tuple[EventValue, ...] = (),
            also_known_as: tuple[str, ...] = ()) -> EventType:
        """A new type, last in the list, shown, with a name no other type has."""
        base = check_event_name(name)
        name, number = base, 2
        while name in self._types:
            name, number = f"{base}_{number}", number + 1
        made = EventType(name, values, also_known_as)
        self._types[name] = made
        self._write()
        return made

    def save(self, old_name: str, changed: EventType) -> None:
        """Changes the type called old_name (a new name keeps its place), or adds it last."""
        new_name = check_event_name(changed.name)
        if new_name != old_name and new_name in self._types:
            raise ValueError(f"there is an event {new_name!r} already")
        self._types = {(new_name if n == old_name else n): (changed if n == old_name else t)
                       for n, t in self._types.items()}
        self._types.setdefault(new_name, changed)
        self._flows_made = [new_name if n == old_name else n for n in self._flows_made]
        self._write()

    def delete(self, name: str) -> None:
        if self._types.pop(name, None) is not None:
            self._write()

    def _write(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        write_whole(self._path, json.dumps({"types": [t.to_dict() for t in self._types.values()],
                                            "defaults_added": self._defaults_added, "flows_made": self._flows_made},
                                           indent=2, ensure_ascii=False))
        if self.on_change:
            self.on_change()
