import copy
from typing import Any

from streamer_toolbox.core.data.box_value import understand
from streamer_toolbox.core.variables.boxes.variable_box import GROUP_HINT, VariableBox, keep_in_group
from streamer_toolbox.core.variables.variable_store import VariableStore


class SetField(VariableBox):
    name = "set_field"
    label = "Set field"
    help = "Sets one field of an object variable (a.b for a field inside a field); a variable that doesn't exist " \
           "yet starts as an empty object"
    group = "Variables"
    typed = ("value",)
    variable_fields = ("name",)
    labels = {"group": "Group", "name": "Name"}
    follows = {"name": "group"}  # his 12-08: Group first, Name lists its variables (a new name can be typed)
    hints = {"group": GROUP_HINT}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"group": self.groups_and_none, "name": self.names_in_group}

    async def run(self, group: str = "", name: str = "", field: str = "", value: Any = "") -> dict[str, Any]:
        if not str(name or "").strip():
            raise ValueError("no variable name: pick or type one under Name")
        if not str(field or "").strip():
            raise ValueError("no field: type the field to set (a.b for a field inside a field)")
        whole = understand(self.variables.get(name, {}))  # also an object typed into Set variable as JSON text
        if not isinstance(whole, dict):
            raise ValueError(f"variable {name} is not an object ({whole!r})")
        whole = copy.deepcopy(whole)
        *path, last = str(field).split(".")
        inner = whole
        for part in path:
            if not isinstance(inner.get(part, {}), dict):
                raise ValueError(f"{name}.{part} is not an object")
            inner = inner.setdefault(part, {})
        inner[last] = value
        self.variables.set(name, whole)
        keep_in_group(self.variables, name, group)
        return whole
