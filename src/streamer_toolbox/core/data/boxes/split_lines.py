from streamer_toolbox.core.data.text_lines import text_lines
from streamer_toolbox.core.interfaces.box import Box


class SplitLines(Box):
    """His 12-14: "we need a box to split lines in string" (Split text can't be given a line break)."""

    name = "split_lines"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Split lines"
    help = "Cuts text into a list with one value per line, e.g. for For each. Empty lines are left out unless " \
           "Skip empty lines is off"
    group = "Text"
    flow_only = True
    labels = {"skip_empty": "Skip empty lines", "trim": "Trim spaces"}
    hints = {"trim": "takes the spaces off the start and end of each line"}

    async def run(self, text: str, skip_empty: bool = True, trim: bool = True) -> list[str]:
        return text_lines(text, skip_empty, trim)
