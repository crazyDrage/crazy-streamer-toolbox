import random

from streamer_toolbox.core.interfaces.box import Box


class RandomColour(Box):
    name = "random_colour"
    label = "Random colour"
    help = "A random colour as hex, e.g. #3FA2C7, for any colour field. It picks once, where its run wire reaches " \
           "it: every box it is wired into gets that same colour"
    group = "Random"
    flow_only = True  # a run wire, like Random number: one colour for every box that reads it

    async def run(self) -> str:
        return f"#{random.randrange(0x1000000):06X}"
