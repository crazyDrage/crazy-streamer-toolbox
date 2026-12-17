from typing import Any

from streamer_toolbox.core.interfaces.box import Box


class TempVariable(Box):
    """A value the flow holds until its run wire sets it again (his 12-13: "we need a temp variable box, which will
    set the variable with a trigger. The output stays the same until it get overwritten with a trigger"), like a
    SAMMI button variable. Its output gives the last value in every run of the flow (one Start box sets it, another
    reads it), "" before the first. Kept in memory only: a restart of the toolbox empties it (FlowRunner, `holds`)."""

    name = "temp"
    label = "Temp variable"
    help = "Holds a value for this flow: when its run wire reaches it, it takes Value. Its output gives that value " \
           "from then on, also in later runs, until the run wire reaches it again. Not saved: a restart empties it"
    group = "Variables"
    flow_only = True
    holds = True
    typed = ("value",)
    labels = {"value": "Value"}
    hints = {"value": "What it holds from now on; read only when its run wire reaches it"}

    async def run(self, value: Any = "") -> Any:
        return value
