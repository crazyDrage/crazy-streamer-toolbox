import json
from pathlib import Path

from streamer_toolbox.core.files.write_whole import write_whole


class FlowFolders:
    """What a folder of flows has besides its flows (a folder exists while a flow is in it; this keeps its
    settings when it is empty for a moment): whether it is hidden in the list (his "hide in list" of
    2026-10-29: with many flows, e.g. the alerts' own, the list stays short) and whether it is switched off
    (his "disable the whole folder", same day: none of its flows starts, whatever each one's own switch says).
    Also the order of its flows once he pasted one somewhere (his 11-23: "past will past the copy above the current
    item"): a folder without one stays A-Z; in one with an order, a flow it doesn't know yet comes last.
    In flow_folders.json, next to the flows folder."""

    def __init__(self, path: Path) -> None:
        self._path = path
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        self._hidden = {str(name) for name in data.get("hidden", [])}
        self._off = {str(name) for name in data.get("off", [])}
        self._order = {str(folder): [str(name) for name in names] for folder, names in data.get("order", {}).items()}

    def hidden(self, folder: str) -> bool:
        return bool(folder) and folder in self._hidden

    def all_hidden(self) -> set[str]:
        return set(self._hidden)

    def off(self, folder: str) -> bool:
        return bool(folder) and folder in self._off

    def set_off(self, folder: str, on: bool) -> None:
        """on: the folder is switched off."""
        if not folder or self.off(folder) == on:
            return
        (self._off.add if on else self._off.discard)(folder)
        self._write()

    def set_hidden(self, folder: str, on: bool) -> None:
        if not folder or self.hidden(folder) == on:
            return
        (self._hidden.add if on else self._hidden.discard)(folder)
        self._write()

    def has_order(self, folder: str) -> bool:
        return bool(self._order.get(folder))

    def in_order(self, folder: str, names: list[str]) -> list[str]:
        """These flows of the folder (given A-Z) in the order he put them."""
        kept = [name for name in self._order.get(folder, []) if name in names]
        return kept + [name for name in names if name not in kept]

    def place(self, folder: str, name: str, beside: str, names: list[str], below: bool = False) -> None:
        """Puts flow `name` right above (or below) `beside`. names: all the flows in the folder."""
        order = [n for n in self.in_order(folder, names) if n != name]
        order.insert(order.index(beside) + int(below), name)
        self._order[folder] = order
        self._write()

    def flow_renamed(self, old: str, new: str) -> None:
        """A flow's file name changed: it keeps its place."""
        if any(old in names for names in self._order.values()):
            self._order = {f: [new if n == old else n for n in names] for f, names in self._order.items()}
            self._write()

    def flow_gone(self, name: str) -> None:
        """A flow was deleted: a new one with its name doesn't get its place."""
        if any(name in names for names in self._order.values()):
            self._order = {f: [n for n in names if n != name] for f, names in self._order.items()}
            self._write()

    def renamed(self, old: str, new: str) -> None:
        """A folder got another name: its settings go along ("" = it is gone)."""
        order = self._order.pop(old, None)
        if order and new and new not in self._order:
            self._order[new] = order
        for names in (self._hidden, self._off):
            if old in names:
                names.discard(old)
                if new:
                    names.add(new)
        self._write()

    def _write(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        data = {"hidden": sorted(self._hidden, key=str.casefold), "off": sorted(self._off, key=str.casefold)}
        order = {folder: names for folder, names in self._order.items() if names}
        write_whole(self._path, json.dumps({**data, "order": order} if order else data, indent=2, ensure_ascii=False))
