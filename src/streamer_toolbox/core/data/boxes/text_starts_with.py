from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.interfaces.box import Box


class TextStartsWith(Box):
    name = "starts_with"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Starts with"
    help = "True when the text starts with 'start'"
    group = "Text"
    flow_only = True

    async def run(self, text: str, start: str, ignore_case: bool = False) -> bool:
        text, start = str(text), str(start)
        if to_bool(ignore_case):
            text, start = text.casefold(), start.casefold()
        return text.startswith(start)
