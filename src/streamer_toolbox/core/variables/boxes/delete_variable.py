from streamer_toolbox.core.variables.boxes.variable_box import NO_GROUP, VariableBox
from streamer_toolbox.core.variables.variable_store import VariableStore


class DeleteVariable(VariableBox):
    """His 12-08 (Get variable, then "check where else it needs to be changed"): Group first, Name lists only that
    group's variables; one outside the Group is left alone."""

    name = "delete"
    label = "Delete variable"
    help = "Removes a variable (and its file). A variable that doesn't exist is fine: nothing happens. Gives " \
           "whether there was one. Pick the Group first: Name then lists its variables"
    group = "Variables"
    variable_fields = ("name",)
    labels = {"group": "Group", "name": "Name"}
    follows = {"name": "group"}  # the Name list: the variables of the Group
    hints = {"group": f"Only a variable in this group is removed; \"{NO_GROUP}\": only one without a group. One "
                      "outside it stays (gives no). Empty: any variable",
             "name": "The variables of the Group above"}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"group": self.groups_and_none, "name": self.names_in_group}

    async def run(self, group: str = "", name: str = "") -> bool:
        if not str(name or "").strip() or name not in self.variables.names() or not self.in_group(name, group):
            return False
        self.variables.delete(name)
        return True
