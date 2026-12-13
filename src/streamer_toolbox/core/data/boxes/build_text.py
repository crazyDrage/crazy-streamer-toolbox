from typing import Any

from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.variables.text_values import TextValues
from streamer_toolbox.core.variables.variable_store import VariableStore


class BuildText(Box):
    """His notes of 10-29: "a box to build text: {name} just gave {amount} Bits. The input can add values (like
    the output box)". Its values are lines he names (+ Add value, like End's), each with a dot to wire into."""

    name = "build"
    label = "Build text"
    help = "Puts values into a text: {name} in the text is the value of that name. + Add value for each one; wire " \
           "into its dot or type it. E.g. {name} just gave {amount} bits! A variable's name in texts works too: " \
           "{Sub points} or [Sub points]"
    group = "Text"
    flow_only = True
    named_lines = True
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A)
    hints = {"text": "e.g. {name} just gave {amount} bits!"}

    def __init__(self, variables: VariableStore | None = None) -> None:
        self._values = TextValues(variables)

    async def run(self, text: str = "", **values: Any) -> str:
        """Its own lines first, then variables by their name in texts ({Sub points} or [Sub points], his 12-11)."""
        return self._values.fill(text, values)
