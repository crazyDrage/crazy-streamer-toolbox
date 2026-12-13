import json
import logging
from collections.abc import Callable, Iterable
from pathlib import Path

from streamer_toolbox.core.files.write_whole import write_whole

log = logging.getLogger(__name__)
NOT_IN_NAMES = set("[]{}")  # a name stands between them in a text: [Sub points], {Sub points}


class VariableNames:
    """A variable's name in texts (his 12-11: "a global name entry for variables, which can be used in texts like
    [Sub points]"): twitch_sub_points can be "Sub points", so a widget's text or Build text says [Sub points] or
    {Sub points}. Each name belongs to one variable only (upper / lower case don't count). One small file next to
    the variables folder (variable_names.json, {variable: name}), like the groups. A variable without an entry
    has no name in texts."""

    def __init__(self, path: Path, changed: Callable[[], None] = lambda: None) -> None:
        self._path = path
        self._changed = changed  # the store's listeners: a widget's [name] shows another value now
        self._names: dict[str, str] = {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self._names = {str(k): str(v) for k, v in data.items() if str(v).strip()} if isinstance(data, dict) else {}
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            log.warning("variable names not read (%s): texts find no [name] until they are set again", e)

    def of(self, variable: str) -> str:
        return self._names.get(variable, "")

    def variable(self, name: str) -> str:
        """The variable with that name in texts, "" if none."""
        wanted = name.strip().casefold()
        return next((v for v, n in self._names.items() if n.casefold() == wanted), "") if wanted else ""

    def all(self) -> dict[str, str]:
        """{name in texts: variable}, A-Z."""
        return {n: v for v, n in sorted(self._names.items(), key=lambda vn: vn[1].casefold())}

    def put(self, variable: str, name: str) -> None:
        """name "" takes it away. ValueError when another variable has it, or it holds [ ] { }."""
        name = " ".join(str(name or "").split())
        if NOT_IN_NAMES & set(name):
            raise ValueError(f"the name {name!r} can't hold [ ] {{ }}: they mark it in a text")
        owner = self.variable(name)
        if owner and owner != variable:
            raise ValueError(f"{owner} is already called {self._names[owner]!r} in texts")
        if self._names.get(variable, "") == name:
            return
        if name:
            self._names[variable] = name
        else:
            self._names.pop(variable, None)
        self._save()

    def move(self, old: str, new: str) -> None:
        """The variable was renamed: its name in texts goes with it."""
        if old in self._names:
            self._names[new] = self._names.pop(old)
            self._save()

    def forget(self, variables: Iterable[str]) -> None:
        gone = [v for v in variables if v in self._names]
        for variable in gone:
            del self._names[variable]
        if gone:
            self._save()

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        write_whole(self._path, json.dumps(dict(sorted(self._names.items())), indent=2, ensure_ascii=False))
        self._changed()
