import copy
from typing import Any

from streamer_toolbox.core.interfaces.box import Box


class BuildList(Box):
    """A list from lines, like Build object (his 11-25: "we don't have a box for creating a list out of values",
    e.g. the Twitch names of bots that don't show in chat). Each line is one item, wired in or typed, in the order
    the lines have; a line's name is only its label. Empty lines are left out."""

    name = "build"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Build list"
    help = "Builds a list: + Add value for each item, then wire into its dot or type it. The items keep the order " \
           "of the lines; empty lines are left out. Many typed names at once: Split text (separator ,)"
    group = "New list"
    flow_only = True
    named_lines = True

    async def run(self, **values: Any) -> list[Any]:
        return [copy.deepcopy(value) for value in values.values() if value not in ("", None)]
