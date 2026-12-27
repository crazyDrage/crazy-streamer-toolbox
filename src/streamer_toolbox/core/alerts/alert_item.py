from dataclasses import dataclass, fields
from typing import Any

# what an alert is made of (his round 104): kind → its name in the editor
KINDS: dict[str, str] = {"text": "Text", "picture": "Picture or gif", "video": "Video", "sound": "Sound"}
ALIGNS = {"left": "Left", "center": "Middle", "right": "Right"}
LIMITS = {"x": (-100, 200), "y": (-100, 200), "width": (0, 100), "size": (0, 1080), "outline_width": (0, 20),
          "lines": (0, 50), "volume": (0, 1)}


@dataclass(frozen=True)
class AlertItem:
    """One item of an alert (his round 104: "Every item can be sound, video, picture/gif, text"). An alert has a
    list of them (AlertRule.items), shown in that order.

    Not `free`: the items stack like a list where the alert is on the screen (AlertLook.place). `free`: the item
    sits on the canvas at x / y (percent of the canvas: where the left end, middle or right end of its top edge
    is, by `align`), dragged there in the editor; a text on a picture that is a card goes in its box this way.

    A text item: `text` with {user}, {amount}, ... filled in; size in pixels on a 1080 high canvas (0 = the
    alert's text size), color / font ("" = the alert's own), an outline (outline_width pixels of outline_color,
    0 = the usual shadow), width = how much of the canvas's width it may use before it wraps (0 = as wide as it
    needs), lines = how many lines before the rest is cut with "…" (0 = no limit).
    A picture or video item: `file` (a file of this PC, or {name} of a picture input; "" = the file the alert's
    picture input got), size = its height in pixels (0 = its own size, at most 45 % of the screen).
    A sound item: `file`, played when the alert starts. volume (sound and video) is times the alert's volume."""

    kind: str
    text: str = ""
    file: str = ""
    free: bool = False
    x: float = 50.0
    y: float = 50.0
    width: float = 0.0
    size: float = 0.0
    color: str = ""
    font: str = ""
    outline_color: str = ""
    outline_width: float = 0.0
    align: str = "center"
    lines: int = 0
    volume: float = 1.0
    locked: bool = False  # his round 106: "a lock setting, so the item will not move by accident"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AlertItem":
        """What the file holds; a value that is missing or of the wrong kind keeps its default."""
        start = cls(str(data["kind"]))
        values: dict[str, Any] = {"kind": start.kind}
        for field in fields(cls)[1:]:
            default = getattr(start, field.name)
            value = data.get(field.name, default)
            try:
                value = type(default)(value) if not isinstance(default, str) else str(value).strip()
            except (TypeError, ValueError):
                value = default
            if field.name in LIMITS:
                lowest, highest = LIMITS[field.name]
                value = type(default)(max(lowest, min(value, highest)))
            values[field.name] = value
        if field_text := data.get("text"):  # a text's own spaces stay (the rest is trimmed)
            values["text"] = str(field_text)
        if values["align"] not in ALIGNS:
            values["align"] = "center"
        return cls(**values)

    def to_dict(self) -> dict[str, Any]:
        """The kind and what differs from the default (the file stays short)."""
        start = AlertItem(self.kind)
        return {"kind": self.kind, **{f.name: getattr(self, f.name) for f in fields(self)[1:]
                                      if getattr(self, f.name) != getattr(start, f.name)}}

    @property
    def title(self) -> str:
        return KINDS.get(self.kind, self.kind)

    @property
    def shows(self) -> bool:
        """Seen on the canvas (a sound is only heard)."""
        return self.kind != "sound"

    def view(self, index: int, text: str, file: str) -> dict[str, Any]:
        """What the overlay gets for this item, with its words and file filled in. index = its place in the
        alert's list (the editor's frame names a dragged item by it)."""
        return {**{f.name: getattr(self, f.name) for f in fields(self)}, "index": index, "text": text,
                "file": file}

    def plain(self) -> "AlertItem":
        """Its kind, words and file with every look setting back to the start (Back to the start look)."""
        return AlertItem(self.kind, self.text, self.file)
