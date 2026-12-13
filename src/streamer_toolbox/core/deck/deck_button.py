from dataclasses import dataclass, field
from typing import Any

COLORS = ("#6d5dfc", "#1e88e5", "#00897b", "#43a047", "#f9a825", "#ef6c00", "#e53935", "#d81b60", "#8e24aa",
          "#546e7a")  # the colour picker's choices; a button may have any #rrggbb
TEXT_COLOR = "#ffffff"
GO_TO_PAGE = "deck.page"  # a button that shows another page of the deck (params: page); not an action
PAGE_ICON = "arrow_forward"
# what a press does while the button is still busy (his 11-25); "seconds": again_seconds after a press that ran
AGAIN = {"alongside": "Run every press (side by side)", "finish": "Skip presses until it is finished",
         "seconds": "Skip presses for a few seconds"}
AGAIN_SECONDS = 3.0


@dataclass
class DeckButton:
    """One button of the Live deck: what it shows (label, #rrggbb colour, Material icon name) and what a press
    runs: an action (a flow is flow.<name>) with fixed values for its fields (a flow's inputs, e.g. do = stop).
    Its spot on the page is in cells of the page's grid: x, y (from the top left, 0 first) and w, h; x = -1
    means it has none yet (DeckPage.place gives it one). A picture (a file name in DeckImages) shows instead
    of the icon, whole (fill = False) or filling the button. An empty icon = none, only the label (his 12-10:
    "an option to not have an icon (just text)").

    State (his 11-18): `state` names an output of its flow (`active`); while that output's latest value means on
    (DeckStates), the button shows its on look: on_label / on_color / on_icon / on_text_color, each empty = the
    normal one. confirm: a press asks first (end stream, raid). again: a press while it is busy (AGAIN, his
    11-25; DeckPresses keeps track). no_ask (his 11-28, "don't ask" per field): the fields that go along
    empty when left empty, instead of the press asking for them (a field without a default).

    id (his 12-09, like SAMMI's button ID): the button's own name, one per deck (Deck.give_ids). A press gives it
    to its flow's Manual Start box (`id`), and Set / Get button value find the button by it."""

    label: str
    action: str
    params: dict[str, Any] = field(default_factory=dict)
    color: str = COLORS[0]
    icon: str = "play_arrow"
    x: int = -1
    y: int = -1
    w: int = 1
    h: int = 1
    text_color: str = TEXT_COLOR
    image: str = ""
    fill: bool = False
    confirm: bool = False
    state: str = ""
    on_label: str = ""
    on_color: str = ""
    on_icon: str = ""
    on_text_color: str = ""
    again: str = "alongside"
    again_seconds: float = AGAIN_SECONDS
    no_ask: list[str] = field(default_factory=list)
    id: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DeckButton":
        return cls(str(data.get("label", "")), str(data.get("action", "")), dict(data.get("params") or {}),
                   str(data.get("color") or COLORS[0]), str(data.get("icon", "play_arrow") or ""),
                   int(data.get("x", -1)), int(data.get("y", -1)), int(data.get("w", 1)), int(data.get("h", 1)),
                   str(data.get("text_color") or TEXT_COLOR), str(data.get("image") or ""),
                   bool(data.get("fill", False)), bool(data.get("confirm", False)), str(data.get("state") or ""),
                   str(data.get("on_label") or ""), str(data.get("on_color") or ""), str(data.get("on_icon") or ""),
                   str(data.get("on_text_color") or ""),
                   str(data.get("again")) if data.get("again") in AGAIN else "alongside",
                   max(0.0, float(data.get("again_seconds", AGAIN_SECONDS))),
                   [str(n) for n in data.get("no_ask") or []], str(data.get("id") or "").strip())

    def to_dict(self) -> dict[str, Any]:
        return {"label": self.label, "action": self.action, "params": self.params, "color": self.color,
                "icon": self.icon, "x": self.x, "y": self.y, "w": self.w, "h": self.h,
                "text_color": self.text_color, "image": self.image, "fill": self.fill, "confirm": self.confirm,
                "state": self.state, "on_label": self.on_label, "on_color": self.on_color, "on_icon": self.on_icon,
                "on_text_color": self.on_text_color, "again": self.again, "again_seconds": self.again_seconds,
                "no_ask": self.no_ask, "id": self.id}
