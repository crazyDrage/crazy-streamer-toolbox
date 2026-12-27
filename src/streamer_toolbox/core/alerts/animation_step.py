from dataclasses import dataclass
from typing import Any

LIMITS = {"x": (-4000, 4000), "y": (-4000, 4000), "size": (0, 1000), "seconds": (0, 60), "wait": (0, 60)}


@dataclass(frozen=True)
class AnimationStep:
    """One step of an alert's own animation (his round 104: "a list of places, size, position, and wait time"):
    the whole alert moves to x / y (pixels on a 1920 x 1080 canvas, from where it sits: 0 / 0 = its own place)
    and grows or shrinks to `size` (percent) in `seconds`, then stays there `wait` seconds before the next step.
    A step of 0 seconds jumps there (e.g. the first one, off the screen, to come in from there)."""

    x: float = 0.0
    y: float = 0.0
    size: float = 100.0
    seconds: float = 0.5
    wait: float = 0.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AnimationStep":
        start = cls()
        values = {}
        for name, (lowest, highest) in LIMITS.items():
            try:
                values[name] = max(lowest, min(float(data.get(name, getattr(start, name))), highest))
            except (TypeError, ValueError):
                values[name] = getattr(start, name)
        return cls(**values)

    def to_dict(self) -> dict[str, Any]:
        return {"x": self.x, "y": self.y, "size": self.size, "seconds": self.seconds, "wait": self.wait}
