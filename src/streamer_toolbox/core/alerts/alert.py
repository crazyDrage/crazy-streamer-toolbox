from dataclasses import dataclass
from typing import Any

from streamer_toolbox.core.alerts.alert_look import AlertLook

MIN_SECONDS, MAX_SECONDS = 0.5, 120.0


@dataclass(frozen=True)
class Alert:
    """One alert for the overlay: a line of text (the `highlights` in it are coloured, e.g. the viewer's name), a
    picture / gif / video and a sound (files on this PC, "" = none), how long it stays and how loud it is, and
    a smaller second line (what the viewer wrote with a cheer or resub), and its look (where the text is,
    how it comes in and goes out, sizes and colours). `items` = what an alert of the Alerts tool shows and
    plays (AlertItem.view); empty (a Show alert box) = the text line, picture, sound and message above."""

    text: str = ""
    image: str = ""
    sound: str = ""
    seconds: float = 5.0
    volume: float = 1.0
    highlights: tuple[str, ...] = ()
    message: str = ""
    look: AlertLook = AlertLook()
    items: tuple[dict[str, Any], ...] = ()
    rule: str = ""  # the id of the Alerts tool's alert it is ("" = a Show alert box's): a widget's Alert piece

    def to_dict(self) -> dict[str, Any]:
        """For the backup file (AlertBackup)."""
        return {"text": self.text, "image": self.image, "sound": self.sound, "seconds": self.seconds,
                "volume": self.volume, "highlights": list(self.highlights), "message": self.message,
                "look": self.look.to_dict(), "items": list(self.items), "rule": self.rule}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Alert":
        return cls(str(data.get("text", "")), str(data.get("image", "")), str(data.get("sound", "")),
                   float(data.get("seconds", 5.0)), float(data.get("volume", 1.0)),
                   tuple(str(h) for h in data.get("highlights", ())), str(data.get("message", "")),
                   AlertLook.from_dict(data.get("look")), tuple(data.get("items", ())), str(data.get("rule", "")))

    @property
    def shown_seconds(self) -> float:
        """How long it stays, kept between half a second and two minutes (a typo mustn't block the line)."""
        return max(MIN_SECONDS, min(float(self.seconds), MAX_SECONDS))
