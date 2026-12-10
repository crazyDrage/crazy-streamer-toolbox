from typing import Any

from streamer_toolbox.core.variables.boxes.variable_box import NO_GROUP, VariableBox
from streamer_toolbox.core.variables.variable_store import VariableStore


class GetVariable(VariableBox):
    """A variable's value; his 12-01 ("we need to add a default for `Variables · Get variable` because I can't get
    the variable if it doesn't exist"): Default is given when the variable (or its field) isn't there. Without a
    Default, a missing one stops the flow, as before.

    His 12-08: "the first value should be `group` and the second value should be `name`. The name is connected to
    the group": Name lists only the variables of the Group ("No group": the ones without one), and a variable
    outside it doesn't count. Group empty: any variable, as before."""

    name = "get"
    label = "Get variable"
    help = "Gives a variable's value as it is right now: wire its orange dot into other boxes' fields. It needs no " \
           "run wire, it reads the variable each time a box needs it. Pick the Group first: Name then lists its " \
           "variables. Default: what it gives when there is no such variable yet"
    group = "Variables"
    data_only = True
    variable_fields = ("name",)
    typed = ("default",)
    labels = {"group": "Group", "name": "Name"}
    follows = {"name": "group"}  # the Name list: the variables of the Group
    hints = {"field": "Optional: one field of an object variable, e.g. x of a position (a.b for a field inside a "
                      "field)",
             "default": "Given when the variable or its field doesn't exist (yet), e.g. false. Empty: the flow "
                        "stops there with \"no variable\"",
             "group": f"Only a variable in this group counts; \"{NO_GROUP}\": only one without a group. A variable "
                      "outside it is like no variable (Default). Empty: any variable",
             "name": "The variables of the Group above"}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"group": self.groups_and_none, "name": self.names_in_group}

    async def run(self, group: str = "", name: str = "", field: str = "", default: Any = None) -> Any:
        group = str(group or "").strip()
        try:
            if not str(name or "").strip():
                raise KeyError("no variable name: pick one under Name")
            if not self.in_group(name, group):
                raise KeyError(f"no variable {name!r} in the group {group!r}")
            return self.variables.lookup(f"{name}.{field}" if field else name)
        except KeyError:
            if default is None or default == "":
                raise
            return default
