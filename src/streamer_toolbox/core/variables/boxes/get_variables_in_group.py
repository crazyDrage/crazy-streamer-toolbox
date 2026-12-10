from streamer_toolbox.core.variables.boxes.variable_box import VariableBox
from streamer_toolbox.core.variables.variable_store import VariableStore


class GetVariablesInGroup(VariableBox):
    """His 12-07 (variable groups for many generated names): "it would be handy" to read a group in a flow; then
    "should only get the variable names. We can loop over it with a different box" (For each, Get variable)."""

    name = "get_group"
    label = "Get variables in group"
    help = "The names of the variables in a group (Set variable's Group), as a list: loop over it with For each " \
           "and read each one with Get variable. An empty or unknown group gives an empty list"
    group = "Variables"
    data_only = True  # the toolbox's own values, like Get variable: no run wire (his rule)
    labels = {"group": "Group"}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"group": self.group_names}

    async def run(self, group: str) -> list[str]:
        return [n for n in self.variables.groups.members(str(group or "").strip()) if n in self.variables.names()]
