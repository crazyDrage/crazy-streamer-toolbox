from streamer_toolbox.core.variables.boxes.variable_box import grouped_names, groups_and_none, names_in_group
from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.variables.variable_store import VariableStore


PLACES = ["end", "start"]


class ListBox(Box):
    """What the list boxes share (not a box itself: it has no run).

    List boxes (SAMMI's arrays), e.g. the names of the saved VTS spots. Add / Remove change a list variable;
    the others take a list (by wire or ${var.name}) and give back a value or a new list (store it with Set
    variable to keep it). Positions count from 1; -1 is the last one."""

    def __init__(self, variables: VariableStore) -> None:
        self._variables = variables

    async def names(self) -> list[str] | dict[str, dict[str, str]]:
        return grouped_names(self._variables)  # with a group picker once there are groups (his 12-07)

    async def group_names(self) -> list[str]:
        return self._variables.groups.names()

    async def groups_and_none(self) -> list[str]:
        return groups_and_none(self._variables)

    async def names_in_group(self, group: str = "") -> list[str] | dict[str, str]:
        """Add / Remove's Name list follows their Group (his 12-08), like the variable boxes."""
        return names_in_group(self._variables, group)
