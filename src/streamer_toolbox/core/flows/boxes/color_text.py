import colorsys
import re
from dataclasses import dataclass

from streamer_toolbox.core.flows.boxes.css_colors import CSS_COLORS

HEX = re.compile(r"#?([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})")
CALL = re.compile(r"(rgba?|hsla?)\((.*)\)")


@dataclass(frozen=True)
class ColorText:
    """One colour read from text, for the Colour boxes (his 12-10): red, green, blue 0-255 and alpha 0-1
    (1 = not see-through). `read` takes every way a colour is written: #rgb, #rgba, #rrggbb, #rrggbbaa (the #
    may be left out), rgb(2, 35, 35), rgba(2, 35, 35, 0), hsl(...) / hsla(...), plain numbers "2 35 35" or
    "2, 35, 35, 0", and colour names (red). An alpha (4th number) from 0 to 1 is a share like in rgba(); above 1
    it counts 0-255; "50%" is a share too."""

    red: int
    green: int
    blue: int
    alpha: float = 1.0

    @classmethod
    def read(cls, text: object) -> "ColorText":
        said = str(text).strip().lower()
        if said in CSS_COLORS:
            said = CSS_COLORS[said]
        if match := HEX.fullmatch(said):
            digits = match.group(1)
            if len(digits) <= 4:
                digits = "".join(d * 2 for d in digits)
            numbers = [int(digits[i:i + 2], 16) for i in range(0, len(digits), 2)]
            return cls(*numbers[:3], numbers[3] / 255 if len(numbers) == 4 else 1.0)
        call = CALL.fullmatch(said)
        parts = [p for p in re.split(r"[\s,/]+", call.group(2) if call else said) if p]
        if len(parts) not in (3, 4):
            raise ValueError(f"{text!r} is not a colour: try #ff8000, rgb(255, 128, 0), 255 128 0 or orange")
        alpha = cls._alpha(parts[3], text) if len(parts) == 4 else 1.0
        if call and call.group(1).startswith("hsl"):
            hue, saturation, light = (cls._number(parts[0].removesuffix("deg"), text) / 360 % 1,
                                      cls._share(parts[1], text), cls._share(parts[2], text))
            red, green, blue = colorsys.hls_to_rgb(hue, light, saturation)
            return cls(*(round(v * 255) for v in (red, green, blue)), alpha)
        return cls(*(cls._channel(p, text) for p in parts[:3]), alpha)

    @classmethod
    def from_hls(cls, hue: float, light: float, saturation: float, alpha: float) -> "ColorText":
        return cls(*(round(v * 255) for v in colorsys.hls_to_rgb(hue % 1, light, saturation)), alpha)

    def hls(self) -> tuple[float, float, float]:
        return colorsys.rgb_to_hls(self.red / 255, self.green / 255, self.blue / 255)

    def hex(self, with_alpha: bool = False) -> str:
        """#RRGGBB; #RRGGBBAA with alpha (always with_alpha, else only when it is see-through)."""
        text = f"#{self.red:02X}{self.green:02X}{self.blue:02X}"
        return text + f"{round(self.alpha * 255):02X}" if with_alpha or self.alpha < 1 else text

    def alpha_text(self) -> str:
        return f"{round(self.alpha, 3):g}"

    @staticmethod
    def _number(part: str, text: object) -> float:
        try:
            return float(part)
        except ValueError:
            raise ValueError(f"{text!r} is not a colour: {part!r} is not a number") from None

    @classmethod
    def _channel(cls, part: str, text: object) -> int:
        value = cls._number(part[:-1], text) * 2.55 if part.endswith("%") else cls._number(part, text)
        return min(max(round(value), 0), 255)

    @classmethod
    def _share(cls, part: str, text: object) -> float:
        value = cls._number(part.removesuffix("%"), text) / 100
        return min(max(value, 0.0), 1.0)

    @classmethod
    def _alpha(cls, part: str, text: object) -> float:
        if part.endswith("%"):
            return cls._share(part, text)
        value = cls._number(part, text)
        return min(max(value if value <= 1 else value / 255, 0.0), 1.0)
