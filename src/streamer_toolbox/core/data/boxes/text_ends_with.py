from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.interfaces.box import Box


class TextEndsWith(Box):
    name = "ends_with"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Ends with"
    help = "True when the text ends with 'end'"
    group = "Text"
    flow_only = True

    async def run(self, text: str, end: str, ignore_case: bool = False) -> bool:
        text, end = str(text), str(end)
        if to_bool(ignore_case):
            text, end = text.casefold(), end.casefold()
        return text.endswith(end)
