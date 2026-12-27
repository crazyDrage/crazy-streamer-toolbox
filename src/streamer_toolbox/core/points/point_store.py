import json
import logging
import shutil
import time
from pathlib import Path
from typing import Any

from streamer_toolbox.core.files.write_whole import write_whole
from streamer_toolbox.core.points.point_history import PointHistory

log = logging.getLogger(__name__)
Viewer = str | tuple[str, str]  # a name, or (name, user_id)


class PointStore:
    """The viewers' points (the toolbox's own currency, like Mix It Up's): one number per viewer, kept in one
    file (config/points/points.json). Points never go below 0.

    A viewer is someone on a platform. With their user_id (Twitch's id, in every event) the points belong to the
    id, so a viewer who changes their name keeps them, and the new name is taken over (his 11-24). Without an id
    a name finds whoever has that name now; names count without upper / lower case, so "VexFan" and "vexfan" on
    Twitch are one viewer, and the same name on YouTube is another. A viewer kept by name only (before ids, or a
    box without one) moves to the id the first time it comes with one. The name is shown the way it was written
    with capitals, when it ever was (chat's login is all small).

    A damaged file is never overwritten with nothing (his 11-24): it is copied next to it as
    points.damaged-<date>.json first, and `problem` says so (the Points page shows it). A file that can't be
    read at all isn't written to until the next start. Every change goes into the history (`history`)."""

    def __init__(self, path: Path | None = None, history: PointHistory | None = None) -> None:
        self._path = path
        self.history = history or PointHistory()
        self.problem = ""  # what went wrong with the file at the start ("" = nothing)
        self._frozen = False  # the file couldn't be read: don't write over it
        self._viewers: dict[str, dict[str, Any]] = {}  # "twitch#123" or "twitch:vexfan" → {"name", "platform", "points", "id"}
        self._names: dict[str, str] = {}  # "twitch:vexfan" → the key of whoever has that name now
        if path is not None and path.is_file():
            self._load(path)
        for key, entry in self._viewers.items():
            self._names[_name_key(entry.get("name") or key.partition(":")[2], entry.get("platform", ""))] = key

    def get(self, viewer: str, platform: str = "twitch", user_id: str = "") -> int:
        key = self._find(viewer, platform, user_id)
        return self._viewers[key]["points"] if key else 0

    def add(self, viewer: str, amount: int, platform: str = "twitch", user_id: str = "", why: str = "") -> int:
        """Gives points (a minus number takes them, down to 0). The viewer's points after it."""
        return self.add_many([(viewer, user_id)], amount, platform, why)[0]

    def add_many(self, viewers: list[Viewer], amount: int, platform: str = "twitch", why: str = "") -> list[int]:
        """The same amount for several viewers (names, or (name, user_id)), written to the file once."""
        pairs = [(viewer, "") if isinstance(viewer, str) else (str(viewer[0]), str(viewer[1] or ""))
                 for viewer in viewers]
        if any(not name.strip() and not user_id for name, user_id in pairs):
            raise ValueError("a viewer needs a name")
        after, changes = [], []
        for name, user_id in pairs:
            entry = self._entry(name, platform, user_id)
            before = entry["points"]
            entry["points"] = max(0, before + int(amount))
            after.append(entry["points"])
            if entry["points"] != before:
                changes.append(_change(entry, entry["points"] - before, why))
        self._keep()
        self.history.write(changes)
        return after

    def set(self, viewer: str, points: int, platform: str = "twitch", user_id: str = "", why: str = "") -> int:
        return self.add(viewer, int(points) - self.get(viewer, platform, user_id), platform, user_id, why)

    def spend(self, viewer: str, amount: int, platform: str = "twitch", user_id: str = "", why: str = "") -> bool:
        """Takes the amount if the viewer has that much; False (and nothing taken) if not."""
        if int(amount) < 0 or self.get(viewer, platform, user_id) < int(amount):
            return False
        self.add(viewer, -int(amount), platform, user_id, why)
        return True

    def top(self, count: int = 10) -> list[dict[str, Any]]:
        """The viewers with the most points: [{"user", "platform", "points"}], most first."""
        return [{"user": entry.get("name", ""), "platform": entry.get("platform", ""), "points": entry["points"]}
                for entry in self._ranked()[:max(0, int(count))]]

    def all(self) -> list[dict[str, Any]]:
        """Everyone, most points first, with their user_id ("" when not known yet)."""
        return [{"user": entry.get("name", ""), "platform": entry.get("platform", ""), "points": entry["points"],
                 "user_id": entry.get("id", "")} for entry in self._ranked()]

    def remove(self, viewer: str, platform: str = "twitch", user_id: str = "", why: str = "") -> None:
        key = self._find(viewer, platform, user_id)
        if key is None:
            return
        entry = self._viewers.pop(key)
        self._names = {name: kept for name, kept in self._names.items() if kept != key}
        self._keep()
        self.history.write([_change(entry, -entry["points"], why, after=0)])  # also with 0: he removed someone

    def _find(self, viewer: str, platform: str, user_id: str = "") -> str | None:
        name = _name_key(viewer, platform)
        if not user_id:
            return self._names.get(name)
        key = _id_key(user_id, platform)
        if key in self._viewers:
            return key
        by_name = self._names.get(name)
        if by_name is not None and not self._viewers[by_name].get("id"):  # kept by name before its id was known
            return by_name
        return None  # nobody yet, or the name belongs to someone else (it was free again after a rename)

    def _entry(self, viewer: str, platform: str, user_id: str) -> dict[str, Any]:
        """The viewer's entry, made when new; moved to the id and renamed when that's newer."""
        key = self._find(viewer, platform, user_id)
        if key is None:
            key = _id_key(user_id, platform) if user_id else _name_key(viewer, platform)
            self._viewers.setdefault(key, {"points": 0})  # an old name-only entry nobody's name points at
        elif user_id and key != _id_key(user_id, platform):
            self._viewers[_id_key(user_id, platform)] = self._viewers.pop(key)
            self._names = {name: kept for name, kept in self._names.items() if kept != key}
            key = _id_key(user_id, platform)
        entry = self._viewers[key]
        # only an id (Stream Avatars' script, for a viewer it forgot): the kept name stays, a new one is the id
        written = str(viewer).strip().lstrip("@") or str(entry.get("name") or user_id)
        old = str(entry.get("name", ""))
        if not old or old.casefold() != written.casefold() or written != written.casefold():
            if old and old.casefold() != written.casefold() and self._names.get(_name_key(old, platform)) == key:
                del self._names[_name_key(old, platform)]  # renamed: the old name is free again
            entry["name"] = written  # new, renamed, or "VexFan" beats the login "vexfan"
        entry["platform"] = _platform(platform)
        if user_id:
            entry["id"] = str(user_id)
        self._names[_name_key(written, platform)] = key
        return entry

    def _ranked(self) -> list[dict[str, Any]]:
        return sorted(self._viewers.values(), key=lambda entry: (-entry["points"], entry.get("name", "").casefold()))

    def _load(self, path: Path) -> None:
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as e:
            self._freeze(f"{path.name} could not be read ({e})")
            return
        try:
            kept = json.loads(raw)
        except ValueError:
            kept = None
        good = {key: value for key, value in kept.items() if isinstance(value, dict)
                and isinstance(value.get("points"), int)} if isinstance(kept, dict) else {}
        if isinstance(kept, dict) and len(good) == len(kept):
            self._viewers = good
            return
        aside = path.with_name(f"{path.stem}.damaged-{time.strftime('%Y%m%d-%H%M%S')}{path.suffix}")
        try:
            shutil.copy2(path, aside)
        except OSError as e:
            self._freeze(f"{path.name} is damaged and could not be copied aside ({e})")
            return
        self._viewers = good
        self._keep()  # what could be read, so the next start is clean (the damaged one is kept aside)
        lost =f"{len(kept) - len(good)} of {len(kept)} viewers could not be read" if isinstance(kept, dict) \
            else "nothing in it could be read"
        self.problem = f"{path.name} was damaged: {lost}. The damaged file is kept as {aside.name}."
        log.error("points: %s", self.problem)

    def _freeze(self, why: str) -> None:
        self._frozen = True
        self.problem = f"{why}. Points are not saved until the toolbox is started again, so the file isn't " \
                       "overwritten."
        log.error("points: %s", self.problem)

    def _keep(self) -> None:
        if self._path is None or self._frozen:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        write_whole(self._path, json.dumps(self._viewers, ensure_ascii=False))


def _change(entry: dict[str, Any], change: int, why: str, after: int | None = None) -> dict[str, Any]:
    """One history line: `after` is the number after the change (default: what the entry has now)."""
    return {"platform": entry.get("platform", ""), "user": entry.get("name", ""), "user_id": entry.get("id", ""),
            "change": change, "points": entry["points"] if after is None else after, "why": why}


def _platform(platform: str) -> str:
    return str(platform or "twitch").strip().casefold() or "twitch"


def _name_key(viewer: str, platform: str) -> str:
    return f"{_platform(platform)}:{str(viewer).strip().lstrip('@').casefold()}"


def _id_key(user_id: str, platform: str) -> str:
    return f"{_platform(platform)}#{str(user_id).strip()}"
