from streamer_toolbox.core.variables.boxes.variable_box import NO_GROUP, VariableBox
from streamer_toolbox.core.variables.variable_store import VariableStore


class VariableExists(VariableBox):
    """His 12-07: "We need a check if a variable exist with trigger": goes on one way or the other, like If; and
    "same for Variable exists": a Group, like Get variable's. His 12-08 ("you need to do the same for `Variables ·
    Variable exists`"): Group first, Name lists only that group's variables, like Get variable."""

    name = "exists"
    label = "Variable exists"
    help = "Goes on through 'then' if the variable is there (and its field, when one is given), else 'else'. " \
           "Pick the Group first: Name then lists its variables"
    group = "Variables"
    ports = ("then", "else")
    flow_only = True
    variable_fields = ("name",)
    labels = {"group": "Group", "name": "Name"}
    follows = {"name": "group"}  # the Name list: the variables of the Group
    hints = {"field": "Optional: one field of an object variable, e.g. x of a position (a.b for a field inside a "
                      "field)",
             "group": f"Only a variable in this group counts; \"{NO_GROUP}\": only one without a group. One "
                      "outside it goes 'else'. Empty: any variable",
             "name": "The variables of the Group above"}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"group": self.groups_and_none, "name": self.names_in_group}

    async def run(self, group: str = "", name: str = "", field: str = "") -> bool:
        if not str(name or "").strip() or not self.in_group(name, group):
            return False
        try:
            self.variables.lookup(f"{name}.{field}" if field else name)
        except KeyError:
            return False
        return True
