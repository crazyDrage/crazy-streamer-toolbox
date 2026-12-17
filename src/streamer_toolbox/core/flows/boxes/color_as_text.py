from typing import Any

from streamer_toolbox.core.actions.fixed_choices import fixed_choices
from streamer_toolbox.core.flows.boxes.color_text import ColorText
from streamer_toolbox.core.interfaces.box import Box

KINDS = {"hex": "#RRGGBB", "hex_alpha": "#RRGGBBAA", "rgb": "rgb(r, g, b)", "rgba": "rgba(r, g, b, a)",
         "numbers": "r g b", "numbers_alpha": "r g b a", "hsl": "hsl(h, s%, l%)"}


class ColorAsText(Box):
    name = "color_as_text"
    data_only = True  # no run wire: only works out a value from its inputs (his rule, round 62 A / notes 10-29)
    label = "Write colour as text"
    help = "Writes a colour (#FF8000 or any way Colour from text reads) the way you pick: rgb(255, 128, 0), " \
           "255 128 0 ...; also gives red, green, blue (0-255) and alpha (0-1) each on their own"
    group = "Colour"
    flow_only = True
    labels = {"color": "Colour", "give_as": "Give it as"}
    options = {"give_as": fixed_choices(KINDS)}
    hints = {"color": "#FF8000, rgb(...), 255 128 0, orange ...",
             "give_as": "a = alpha, how see-through: 0 = not seen, 1 = fully seen"}
    outputs = {"text": "text", "red": "number", "green": "number", "blue": "number", "alpha": "number"}

    async def run(self, color: str, give_as: str = "hex") -> dict[str, Any]:
        if give_as not in KINDS:
            raise ValueError(f"Give it as must be one of {', '.join(KINDS)}, not {give_as!r}")
        value = ColorText.read(color)
        r, g, b, a = value.red, value.green, value.blue, value.alpha_text()
        hue, light, saturation = value.hls()
        text = {"hex": value.hex()[:7], "hex_alpha": value.hex(with_alpha=True),
                "rgb": f"rgb({r}, {g}, {b})", "rgba": f"rgba({r}, {g}, {b}, {a})",
                "numbers": f"{r} {g} {b}", "numbers_alpha": f"{r} {g} {b} {a}",
                "hsl": f"hsl({round(hue * 360)}, {round(saturation * 100)}%, {round(light * 100)}%)"}[give_as]
        return {"text": text, "red": r, "green": g, "blue": b, "alpha": round(value.alpha, 3)}
