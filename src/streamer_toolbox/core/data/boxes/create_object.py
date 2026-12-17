import copy
from typing import Any

from streamer_toolbox.core.interfaces.box import Box


class CreateObject(Box):
    """An object made once per run and kept for the rest of it (his 12-01: "The box will be run before the loop,
    and this will create the object. the `Objects · Set in object` box will set the value"). Its lines are the
    starting keys, like Build object's. A Set in object box run on a wire, with this box wired whole into its
    object, puts its result back in here (FlowRunner._write_back), so a For each builds up one object, round by
    round; every later read gets the object so far. Each run of the flow has its own (two chat messages at once
    don't mix). Not run on a wire, it is made the first time something reads it."""

    name = "create"
    label = "Start a growing object"
    help = "Creates an object once per run and keeps it: + Add value for its first keys. Set in object, run on a " \
           "wire with this box in its Object, adds to it (e.g. in a For each). Reading it gives the object so far"
    group = "Change"
    flow_only = True
    named_lines = True
    keeps = True

    async def run(self, **values: Any) -> dict[str, Any]:
        return copy.deepcopy(values)
