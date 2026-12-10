from streamer_toolbox.core.variables.boxes.variable_box import VariableBox
from streamer_toolbox.core.variables.variable_store import VariableStore


class DeleteVariablesInGroup(VariableBox):
    """His 12-07 (variable groups for many generated names): the Variables page's "Delete all in group" as a box."""

    name = "delete_group"
    label = "Delete variables in group"
    help = "Removes every variable in a group (Set variable's Group), with their files. An empty or unknown group: " \
           "nothing happens. Gives how many were removed"
    group = "Variables"
    labels = {"group": "Group"}
    outputs = {"deleted": "number"}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"group": self.group_names}

    async def run(self, group: str) -> dict[str, int]:
        names = self.variables.groups.members(str(group or "").strip()) if str(group or "").strip() else []
        for name in names:
            self.variables.delete(name)
        return {"deleted": len(names)}
