import copy
from typing import Any

from streamer_toolbox.core.interfaces.box import Box


class CreateList(Box):
    """A list made once per run and kept for the rest of it (his 12-07: "We are missing a `create list` box similar
    to the `Objects · Create object` box"). Its lines are the starting items, like Build list's. Insert into list
    or Remove at position, run on a wire with this box wired whole into its List, puts its result back in here
    (FlowRunner._write_back), so a For each builds up one list, round by round; every later read gets the list
    so far. Each run of the flow has its own. Not run on a wire, it is made the first time something reads it."""

    name = "create"
    label = "Start a growing list"
    help = "Creates a list once per run and keeps it: + Add value for its first items (empty lines are left out). " \
           "Insert into list or Remove at position, run on a wire with this box in its List, change it (e.g. in a " \
           "For each). Reading it gives the list so far"
    group = "New list"
    flow_only = True
    named_lines = True
    keeps = True

    async def run(self, **values: Any) -> list[Any]:
        return [copy.deepcopy(value) for value in values.values() if value not in ("", None)]
