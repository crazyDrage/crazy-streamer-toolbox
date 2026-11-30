import json
import logging
import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)
LIMIT = 5_000_000  # bytes; then the file becomes history.old.jsonl (the one before that is dropped)


class PointHistory:
    """Every change of a viewer's points, one line each (config/points/history.jsonl): when, who, how many, the
    number after it and why ("time", "follow", "flow", "by hand", ...). So he can see where a viewer's points came
    from and set a wrong number back by hand (his 11-24 "needs work").

    Bounded: past 5 MB the file is renamed to history.old.jsonl, so at most two files are kept (about 80 000
    changes). A history that can't be written is logged; the points themselves don't depend on it."""

    def __init__(self, path: Path | None = None, now: Callable[[], datetime] = datetime.now) -> None:
        self._path = path
        self._now = now

    def write(self, changes: list[dict[str, Any]]) -> None:
        """changes: [{"platform", "user", "user_id", "change", "points", "why"}]."""
        if self._path is None or not changes:
            return
        at = self._now().isoformat(timespec="seconds")
        lines = "".join(json.dumps({"at": at, **change}, ensure_ascii=False) + "\n" for change in changes)
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            if self._path.is_file() and self._path.stat().st_size > LIMIT:
                os.replace(self._path, self._old())
            with self._path.open("a", encoding="utf-8") as file:
                file.write(lines)
        except OSError as e:
            log.warning("points: the history could not be written (%s)", e)

    def of(self, platform: str, user: str, user_id: str = "", count: int = 20) -> list[dict[str, Any]]:
        """The viewer's last changes, newest first: by user_id when given, else by name."""
        if self._path is None:
            return []
        platform = str(platform or "twitch").strip().casefold()
        name = str(user).strip().lstrip("@").casefold()
        found: list[dict[str, Any]] = []
        for path in (self._path, self._old()):
            for line in reversed(_lines(path)):
                try:
                    change = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(change, dict) or change.get("platform") != platform:
                    continue
                if (change.get("user_id") == user_id) if user_id else \
                        str(change.get("user", "")).casefold() == name:
                    found.append(change)
                    if len(found) >= count:
                        return found
        return found

    def _old(self) -> Path:
        return self._path.with_name(f"{self._path.stem}.old{self._path.suffix}")


def _lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
