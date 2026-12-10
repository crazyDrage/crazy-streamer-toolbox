from collections.abc import AsyncIterator

from streamer_toolbox.core.flows.box_signals import ALWAYS, NEXT
from streamer_toolbox.core.interfaces.box import Box


class Repeat(Box):
    """His 12-09: "this loop boxes needs an `next` trigger input ... `Logic · Repeat` needs an number output, too":
    a 'next' dot like For each's (a wire into it starts the next round, while this one goes on) and the orange dot
    'number' (1, 2, 3, ...)."""

    name = "repeat"
    label = "Repeat"
    help = "Runs what's wired to 'each' this many times, one after the other: the next round starts when the boxes " \
           "after 'each' are done, or as soon as a wire reaches its 'next' dot. 'number' counts 1, 2, 3, ...; then " \
           "goes on through 'done'"
    group = "Repeat"
    ports = ("each", "done")
    flow_only = True
    labels = {"times": "How many times"}
    outputs = {"number": "number"}
    entries = (NEXT,)
    alongside = ALWAYS  # two runs of the flow each repeat on their own
    hints = {"times": "Wire into its 'next' dot to start the next round earlier: then a round can still wait and "
                      "do more while the next one runs"}

    async def run(self, times: int = 2) -> AsyncIterator[str | tuple[str, dict[str, int]]]:
        count = max(int(times or 0), 0)  # a bad number fails the box before the first round

        async def rounds() -> AsyncIterator[str | tuple[str, dict[str, int]]]:
            for number in range(1, count + 1):
                yield "each", {"number": number}  # its orange dot while the round runs
            yield "done"

        return rounds()
