from dataclasses import dataclass

FLOW, TEMPLATE, BUTTON = "flow", "template", "button"


@dataclass(frozen=True)
class FlowUse:
    """One place that runs a flow: another flow with a box of it, a template with one, or a Live button."""

    kind: str      # FLOW, TEMPLATE or BUTTON
    title: str     # the flow's / template's / button's name
    where: str     # its folder and boxes ("Twitch · boxes n1, n4"), the button's page
    address: str   # the toolbox page that shows it
    off: bool = False  # it is there but doesn't run it now (that flow, or every box of it there, is switched off)
