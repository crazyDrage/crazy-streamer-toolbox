from typing import Any

from streamer_toolbox.core.variables.boxes.variable_box import VariableBox
from streamer_toolbox.core.variables.variable_store import VariableStore


class GetVariable(VariableBox):
    """A variable's value; his 12-01 ("we need to add a default for `Variables · Get variable` because I can't get
    the variable if it doesn't exist"): Default is given when the variable (or its field) isn't there. Without a
    Default, a missing one stops the flow, as before."""

    name = "get"
    label = "Get variable"
    help = "Gives a variable's value as it is right now: wire its orange dot into other boxes' fields. It needs no " \
           "run wire, it reads the variable each time a box needs it. Default: what it gives when there is no such "            "variable yet"
    group = "Variables"
    data_only = True
    variable_fields = ("name",)
    typed = ("default",)
    hints = {"field": "Optional: one field of an object variable, e.g. x of a position (a.b for a field inside a "
                      "field)",
             "default": "Given when the variable or its field doesn't exist (yet), e.g. false. Empty: the flow "
                        "stops there with \"no variable\""}

    def __init__(self, variables: VariableStore) -> None:
        super().__init__(variables)
        self.options = {"name": self.names}

    async def run(self, name: str, field: str = "", default: Any = None) -> Any:
        try:
            return self.variables.lookup(f"{name}.{field}" if field else name)
        except KeyError:
            if default is None or default == "":
                raise
            return default
