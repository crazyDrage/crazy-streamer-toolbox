from dataclasses import dataclass, fields
from typing import Any

from streamer_toolbox.core.alerts.animation_step import AnimationStep

CUSTOM = "custom"  # "How it comes in": its own steps (his round 104), AlertLook.steps
ANIMATIONS_IN = {"fade": "Fade in", "slide_down": "Slide in from above", "slide_up": "Slide in from below",
                 "zoom": "Grow", "pop": "Pop", CUSTOM: "My own steps"}
ANIMATIONS_OUT = {"fade": "Fade out", "slide_up": "Slide out upwards", "slide_down": "Slide out downwards",
                  "zoom": "Shrink"}
PLACES = {"top": "Top", "center": "Middle", "bottom": "Bottom", "free": "Where I dragged it"}
OUTSIDE = 100  # how far (percent of the screen) a dragged alert's middle may be outside it; alerts.js the same


@dataclass(frozen=True)
class AlertLook:
    """How an alert looks and moves: where its list of items is on the screen (top, middle, bottom, or "free":
    its middle at screen_x / screen_y in percent of the screen, where he dragged it; an item in free position
    has its own spot, see AlertItem), how it comes in (a ready one, or its own `steps`: AnimationStep) and goes
    out, how fast, and what a text item without its own has: text size (pixels on a 1080 high canvas), colours
    ("" = the overlay's own, which OBS's Custom CSS can set) and the font."""

    animation_in: str = "fade"
    animation_out: str = "fade"
    animation_seconds: float = 0.4
    place: str = "top"
    text_size: float = 44.0
    text_color: str = ""
    accent_color: str = ""
    font: str = ""
    screen_x: float = 50.0
    screen_y: float = 50.0
    steps: tuple[AnimationStep, ...] = ()

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "AlertLook":
        """What the file holds; a value that is missing or of the wrong kind keeps its default."""
        data = data or {}
        start = cls()
        values: dict[str, Any] = {}
        for field in fields(cls):
            if field.name == "steps":
                continue
            value = data.get(field.name, getattr(start, field.name))
            try:
                values[field.name] = type(getattr(start, field.name))(value)
            except (TypeError, ValueError):
                values[field.name] = getattr(start, field.name)
        steps = data.get("steps")
        values["steps"] = tuple(AnimationStep.from_dict(s) for s in steps if isinstance(s, dict)) \
            if isinstance(steps, list) else ()
        return cls(**values).checked()

    def checked(self) -> "AlertLook":
        """Names that don't exist fall back, numbers stay in a range the overlay can show."""
        start = AlertLook()
        return AlertLook(
            self.animation_in if self.animation_in in ANIMATIONS_IN else start.animation_in,
            self.animation_out if self.animation_out in ANIMATIONS_OUT else start.animation_out,
            _between(self.animation_seconds, 0, 3), self.place if self.place in PLACES else start.place,
            _between(self.text_size, 10, 200), self.text_color.strip(), self.accent_color.strip(), self.font.strip(),
            # its middle may be far enough out for the whole alert to be outside the frame (his round 72)
            _between(self.screen_x, -OUTSIDE, 100 + OUTSIDE), _between(self.screen_y, -OUTSIDE, 100 + OUTSIDE),
            tuple(self.steps))

    def to_dict(self) -> dict[str, Any]:
        """Only what differs from the default: the file stays short, and so does what the overlay gets (a value
        that isn't sent is the overlay's own, e.g. from Custom CSS)."""
        start = AlertLook()
        data = {f.name: getattr(self, f.name) for f in fields(self)
                if f.name != "steps" and getattr(self, f.name) != getattr(start, f.name)}
        if self.steps:
            data["steps"] = [s.to_dict() for s in self.steps]
        return data

    @property
    def custom(self) -> bool:
        """It comes in with its own steps."""
        return self.animation_in == CUSTOM


def _between(value: float, lowest: float, highest: float) -> float:
    return max(lowest, min(float(value), highest))
