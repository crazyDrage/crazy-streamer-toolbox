import json
import logging
from collections.abc import Iterable
from pathlib import Path

from streamer_toolbox.core.files.write_whole import write_whole

log = logging.getLogger(__name__)

NO_GROUP = "No group"  # the variables without one (the Variables page calls them so too); never a group's name


class VariableGroups:
    """Which group each variable is in (his 12-07: "With the use of a lot of different variable names from
    generating strings, we need at least a group we can set"): the Variables page folds each group, and a group
    can be deleted at once. One small file next to the variables folder (variable_groups.json, {name: group}),
    so the variables' own files stay as they are. A variable without an entry is in no group."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._groups: dict[str, str] = {}
        self._typed: set[str] = set()  # typed in a box's group field, before a variable is in it (not saved)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self._groups = {str(k): str(v) for k, v in data.items() if str(v).strip()} if isinstance(data, dict) else {}
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            log.warning("variable groups not read (%s): every variable shows without a group", e)

    def of(self, name: str) -> str:
        return self._groups.get(name, "")

    def names(self) -> list[str]:
        """The groups there are, A-Z."""
        return sorted(set(self._groups.values()) | self._typed, key=str.casefold)

    def remember(self, group: str) -> None:
        """A group typed in a box (his 12-08: "groups doesn't get updated if I make one in a different window"): a
        group only exists once a variable is in it, so until the flow has run it is kept here, for every other
        group list. Not saved: after a restart it is back once a box with it is opened or the flow ran."""
        group = str(group or "").strip()
        if group and "${" not in group and group != NO_GROUP:
            self._typed.add(group)

    def members(self, group: str) -> list[str]:
        return sorted((n for n, g in self._groups.items() if g == group), key=str.casefold)

    def put(self, name: str, group: str) -> None:
        """group "" takes the variable out of its group."""
        group = str(group or "").strip()
        if self._groups.get(name, "") == group:
            return
        if group:
            self._groups[name] = group
        else:
            self._groups.pop(name, None)
        self._save()

    def forget(self, names: Iterable[str]) -> None:
        gone = [n for n in names if n in self._groups]
        for name in gone:
            del self._groups[name]
        if gone:
            self._save()

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        write_whole(self._path, json.dumps(dict(sorted(self._groups.items())), indent=2, ensure_ascii=False))
