import json
import re
from typing import Any

from streamer_toolbox.core.variables.variable_store import VariableStore

MARKED = re.compile(r"\{([^{}\[\]]+)\}|\[([^{}\[\]]+)\]")


class TextValues:
    """Fills {name} and [name] in a text (his 12-11: "we support {} and []"). A value of its own wins (a Build
    text line of that name: "if we have a local last_follow and a global last_follow, we use the local one"),
    then a variable with that name in texts (VariableNames). What is neither stays as it is, brackets and all,
    so [a note] in a text isn't lost."""

    def __init__(self, variables: VariableStore | None) -> None:
        self._variables = variables

    def fill(self, text: str, local: dict[str, Any] | None = None) -> str:
        local = local or {}

        def value(found: re.Match[str]) -> str:
            name = found.group(1) or found.group(2)
            if name in local:
                return _text(local[name])
            if self._variables is not None:
                variable = self._variables.text_names.variable(name)
                if variable and variable in self._variables.all():
                    return _text(self._variables.get(variable))
            return found.group(0)
        return MARKED.sub(value, text)

    def used(self, text: str) -> list[str]:
        """The variables a text shows by their names in texts (a widget's text updates when one changes)."""
        if self._variables is None:
            return []
        found = (self._variables.text_names.variable(a or b) for a, b in MARKED.findall(text))
        return list(dict.fromkeys(v for v in found if v))


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)
