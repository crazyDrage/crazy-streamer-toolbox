from streamer_toolbox.core.flows.boxes.color_text import ColorText
from streamer_toolbox.core.interfaces.box import Box


class InvertColor(Box):
    name = "invert_color"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Invert colour"
    help = "The opposite colour, as hex (#FFC080 → #003F7F). Keep light and dark: only the colour turns around, " \
           "a light colour stays light (light orange #FFC080 → light blue #80BFFF)"
    group = "Colour"
    flow_only = True
    labels = {"color": "Colour", "keep_light": "Keep light and dark"}
    hints = {"color": "#FF8000, rgb(...), 255 128 0, orange ...",
             "keep_light": "off: light becomes dark too, like a photo negative"}

    async def run(self, color: str, keep_light: bool = False) -> str:
        value = ColorText.read(color)
        if keep_light:
            hue, light, saturation = value.hls()
            return ColorText.from_hls(hue + 0.5, light, saturation, value.alpha).hex()
        return ColorText(255 - value.red, 255 - value.green, 255 - value.blue, value.alpha).hex()
