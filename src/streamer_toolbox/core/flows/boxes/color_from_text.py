from streamer_toolbox.core.flows.boxes.color_text import ColorText
from streamer_toolbox.core.interfaces.box import Box


class ColorFromText(Box):
    name = "color_from_text"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Read colour from text"
    help = "Reads a colour written any way (#ff8000, rgb(255, 128, 0), rgba(...), 255 128 0, orange) and gives " \
           "it as hex: #FF8000, or #FF800080 when it is see-through"
    group = "Colour"
    flow_only = True
    hints = {"text": "#000, #000000, #00000080, rgb(2, 35, 35), rgba(2, 35, 35, 0.5), hsl(180, 90%, 7%), "
                     "2 35 35, 2 35 35 0, red. A 4th number 0-1 is how see-through (0 = not seen), above 1 it "
                     "counts 0-255"}

    async def run(self, text: str) -> str:
        return ColorText.read(text).hex()
