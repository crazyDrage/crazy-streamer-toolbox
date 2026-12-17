from streamer_toolbox.core.interfaces.box import Box


class WaitForAny(Box):
    """His 11-23: "a box like `Logic · Wait for all`, but with only one need to trigger": Wait until connected's
    'connected' and 'timed out' both go in, only one of them ever arrives, and the flow goes on to its end."""

    name = "wait_for_any"
    label = "Go on at first wire"
    help = "Goes on as soon as one box wired into it is done, and only that once: the wires that arrive later are " \
           "ignored. For the two sides of an If or of Wait until connected, or whichever of several boxes is first"
    group = "Wait"
    flow_only = True
    first_only = True

    async def run(self) -> None:
        """Does nothing itself; the FlowRunner lets only the first wire through."""
