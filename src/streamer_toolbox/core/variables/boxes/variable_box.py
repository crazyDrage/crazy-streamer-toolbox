from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.variables.variable_store import VariableStore

from streamer_toolbox.core.variables.variable_groups import NO_GROUP  # noqa: F401 (the boxes import it from here)
# his 12-07: every box that makes or changes a variable can put it into a group, like Set variable
GROUP_HINT = "Puts the variable into this group on the Variables page (folds, and can be deleted at once), e.g. " \
             f"for many names a flow builds; \"{NO_GROUP}\" takes it out of its group. Empty: it stays in the " \
             "group it is in. Name then lists this group's variables"


class VariableBox(Box):
    """What the boxes that work on a variable share: the variables, and `names` for the picker of the field that
    holds a variable's name (set as `options` by each box). Not a box itself: it has no run."""

    def __init__(self, variables: VariableStore) -> None:
        self.variables = variables

    async def names(self) -> list[str]:
        return self.variables.names()

    async def names_by_group(self) -> list[str] | dict[str, dict[str, str]]:
        """The names in their groups (his 12-07: "Get variable needs the group setting, too"): the box form puts a
        group picker in front of the list. No groups yet: the plain list."""
        return grouped_names(self.variables)

    async def group_names(self) -> list[str]:
        """The groups there are, for a Group field."""
        return self.variables.groups.names()

    # his 12-08: Group first and Name follows it (`follows = {"name": "group"}`), in every box with a variable's name

    async def groups_and_none(self) -> list[str]:
        return groups_and_none(self.variables)

    async def names_in_group(self, group: str = "") -> list[str] | dict[str, str]:
        return names_in_group(self.variables, group)

    def in_group(self, name: str, group: str) -> bool:
        return in_group(self.variables, name, group)


def groups_and_none(variables: VariableStore) -> list[str]:
    """A Group list: "No group" (the variables without one), then the groups."""
    return [NO_GROUP, *variables.groups.names()]


def names_in_group(variables: VariableStore, group: str = "") -> list[str] | dict[str, str]:
    """The Name list for the Group: its variables; empty (or only known when the flow runs): every variable, each
    with its group."""
    group = str(group or "").strip()
    names = variables.names()
    if group and "${" not in group:
        return [n for n in names if in_group(variables, n, group)]
    return {n: f"{n} · {variables.groups.of(n)}" if variables.groups.of(n) else n for n in names}


def in_group(variables: VariableStore, name: str, group: str) -> bool:
    """Whether the variable counts for a reading box's Group ("" = any, NO_GROUP = only one without)."""
    group = str(group or "").strip()
    return not group or variables.groups.of(name) == ("" if group == NO_GROUP else group)


def grouped_names(variables: VariableStore) -> list[str] | dict[str, dict[str, str]]:
    """{group: {name: name}} ("No group" for the ones without), or the plain list while there are no groups."""
    groups = variables.groups
    names = variables.names()
    if not any(groups.of(n) for n in names):
        return names
    found: dict[str, dict[str, str]] = {}
    for name in names:
        found.setdefault(groups.of(name) or NO_GROUP, {})[name] = name
    return found


def keep_in_group(variables: VariableStore, name: str, group: str) -> None:
    """A box's Group field: "" leaves the variable in the group it is in, NO_GROUP takes it out of its group."""
    group = str(group or "").strip()
    if group:
        variables.groups.put(name, "" if group == NO_GROUP else group)
