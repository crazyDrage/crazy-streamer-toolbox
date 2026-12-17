from streamer_toolbox.core.interfaces.box import Box


class CutTextEnds(Box):
    name = "cut_ends"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Cut from start and end"
    help = "Takes away that many characters at the start and at the end (\"!fox\" with start 1 → \"fox\")"
    group = "Text"
    flow_only = True

    async def run(self, text: str, start: int = 0, end: int = 0) -> str:
        text, start, end = str(text), int(start or 0), int(end or 0)
        if start < 0 or end < 0:
            raise ValueError("start and end can't be below 0")
        return text[start:len(text) - end] if start + end < len(text) else ""
