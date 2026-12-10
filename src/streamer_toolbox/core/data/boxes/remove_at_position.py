from typing import Any

from streamer_toolbox.core.data.box_value import to_list
from streamer_toolbox.core.interfaces.box import Box


class RemoveAtPosition(Box):
    """The list without one value. Without a wire into it, it works out its value whenever a field needs it; run on
    a wire with a Create list in its List (his 12-07), the new list goes back into that Create list."""

    name = "remove_at"
    writes_back = "items"
    label = "Remove at position"
    help = "The list without the value at a position (1 = first, -1 = last). Run on a wire with a Create list in " \
           "List: that Create list gets the new list"
    group = "New list"
    flow_only = True

    async def run(self, items: Any, position: int = -1) -> list[Any]:
        values, position = to_list(items), int(position)
        if position == 0 or abs(position) > len(values):
            raise IndexError(f"no position {position} in a list of {len(values)}")
        del values[position - 1 if position > 0 else position]
        return values
