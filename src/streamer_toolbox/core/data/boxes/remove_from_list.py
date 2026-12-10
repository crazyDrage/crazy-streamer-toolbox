from typing import Any

from streamer_toolbox.core.data.box_value import same, to_list
from streamer_toolbox.core.data.boxes.list_box import ListBox
from streamer_toolbox.core.variables.boxes.variable_box import GROUP_HINT, keep_in_group
from streamer_toolbox.core.variables.variable_store import VariableStore


class RemoveFromList(ListBox):
    name = "remove"
    label = "Remove from list"
    help = "Takes every copy of a value out of a list variable"
    group = "Change"
    variable_fields = ("name",)
    labels = {"group": "Group", "name": "Name"}
    follows = {"name": "group"}  # his 12-08: Group first, Name lists its variables (a new name can be typed)
    hints = {"group": GROUP_HINT}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"group": self.groups_and_none, "name": self.names_in_group}

    async def run(self, group: str = "", name: str = "", value: Any = "") -> list[Any]:
        if not str(name or "").strip():
            raise ValueError("no variable name: pick or type one under Name")
        items = [i for i in to_list(self._variables.get(name)) if not same(i, value)]
        self._variables.set(name, items)
        keep_in_group(self._variables, name, group)
        return items
