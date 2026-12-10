from typing import Any

from streamer_toolbox.core.variables.boxes.variable_box import GROUP_HINT, VariableBox, keep_in_group
from streamer_toolbox.core.variables.variable_store import VariableStore


class SetVariable(VariableBox):
    name = "set"
    label = "Set variable"
    help = "Stores a value in a variable (kept in a file)"
    group = "Variables"
    typed = ("value",)
    variable_fields = ("name",)
    labels = {"only_if_new": "Only create if none", "group": "Group", "name": "Name"}  # 12-07: "only create if none"
    follows = {"name": "group"}  # his 12-08: Group first, Name lists its variables (a new name can be typed)
    hints = {"only_if_new": "On: only when there is no such variable yet (it gets this value); one that exists "
                            "keeps its own, and that is what goes on. So Get variable always finds it (his round "
                            "90)",
             "group": GROUP_HINT}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"group": self.groups_and_none, "name": self.names_in_group}

    async def run(self, group: str = "", name: str = "", value: Any = "", only_if_new: bool = False) -> Any:
        if not str(name or "").strip():
            raise ValueError("no variable name: pick or type one under Name")
        if only_if_new and name in self.variables.names():
            value = self.variables.get(name)
        else:
            self.variables.set(name, value)
        keep_in_group(self.variables, name, group)
        return value
