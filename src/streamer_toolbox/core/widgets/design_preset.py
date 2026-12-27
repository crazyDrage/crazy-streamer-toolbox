from dataclasses import dataclass, field
from typing import Any

from streamer_toolbox.core.widgets.element_design import ElementDesign
from streamer_toolbox.core.widgets.entry_table import EntryTable


@dataclass(frozen=True)
class DesignPreset:
    """One thing in the widget editor's add list (his round 85: "the items to add should be on the left side in a
    list; we should try to support as much as possible there"): a kind of piece (ElementDesign.KINDS), set up
    for one job, e.g. a text that says the latest follower or a goal bar for subs. `where`: "" anywhere,
    "alert" only in an alert layer (its event's values), "always" only in a layer that is always there (an event
    list). `events`: what an event list shows, `look` a ready-made look for them ("chat": the name on top,
    the message under it)."""

    group: str
    title: str
    icon: str
    kind: str
    where: str = ""
    text: str = ""
    goal: dict[str, Any] = field(default_factory=dict)
    ticker: str = ""
    ticker_variable: str = ""  # the list variable a ticker names, by its name in texts (his round 105)
    style: dict[str, Any] = field(default_factory=dict)
    size: tuple[float, ...] = ()  # width, height
    events: tuple[str, ...] = ()
    look: str = ""
    settings: dict[str, Any] = field(default_factory=dict)

    def fits(self, alert: bool) -> bool:
        return not self.where or (self.where == "alert") == alert

    def add_to(self, design: ElementDesign, layer: int) -> str:
        """The piece, in the middle of the canvas; its name: the preset's title, with 2, 3, ... when it is taken."""
        taken = set(design.pieces(layer))
        name = design.add(layer, self.kind)
        wanted, number = self.title, 2
        while wanted in taken:
            wanted, number = f"{self.title} {number}", number + 1
        if self.text:
            design.set_text(layer, name, self.text)
        if self.goal:
            design.set_goal(layer, name, **self.goal)
        if self.ticker or self.ticker_variable:
            design.set_ticker(layer, name, kind=self.ticker or "follower", variable=self.ticker_variable)
        if self.size:
            design.resize(layer, name, self.size[0], height=self.size[1])
        if self.style:
            design.set_style(layer, name, **self.style)
        for event in self.events:
            design.add_list_event(layer, name, event)
            if self.look == "chat":
                design.set_list_entry(layer, name, event, _chat_look(design.list_entry(layer, name, event)))
        if self.settings:
            design.set_event_list(layer, name, **self.settings)
        return design.rename(layer, name, wanted)


def _chat_look(table: EntryTable) -> EntryTable:
    """The name on top, the message under it. A profile picture is no chat value: a flow can give one."""
    table.set_cell(0, text="{event.data.username}")
    table.set_style(0, fontWeight="bold", color="#ffb347")
    message = table.add(0, "bottom")  # under the name
    table.set_cell(message, text="{event.data.message}")
    table.set_style(None, fontSize="24px", padding="8px 12px")
    return table


def _value(title: str, text: str) -> DesignPreset:
    return DesignPreset(EXAMPLES + "live values", title, "bolt", "text", "", text)


def _goal(title: str, variable: str = "", value: str = "follower-session.count") -> DesignPreset:
    return DesignPreset(EXAMPLES + "goal bars", title, "flag", "goal",
                        goal={"variable": variable, "value": value, "label": f"{title}: {{value}} / {{target}}"})


def _recent(title: str, variable: str = "", kind: str = "") -> DesignPreset:
    return DesignPreset(EXAMPLES + "recent names", title, "view_carousel", "latestTicker", ticker=kind,
                        ticker_variable=variable)


EXAMPLES = "Examples: "
ACTIVE = "Active parts"
# his round 105: plain pieces, then the parts that follow the stream by themselves (one of each kind, set up in
# its settings), then ready-made examples of them "after everything else". The goal bars and recent names count
# the twitch_variables (by their name in texts); tips have no variable: those use the stream data
PRESETS = (
    DesignPreset("Pieces", "Text", "title", "text"),
    DesignPreset("Pieces", "Picture or GIF", "image", "image"),
    DesignPreset("Pieces", "Video", "movie", "video"),
    DesignPreset("Pieces", "Sound", "volume_up", "audio", "alert"),
    DesignPreset("Pieces", "Shape", "crop_square", "shape"),
    DesignPreset("Pieces", "Circle", "circle", "shape", size=(200, 200), style={"borderRadius": "50%"}),
    DesignPreset("Pieces", "Line", "horizontal_rule", "shape", size=(600, 6), style={"borderRadius": "3px"}),
    DesignPreset("Pieces", "Alert", "campaign", "alert", "always"),
    DesignPreset("This alert", "Their name", "person", "text", "alert", "{event.data.username}"),
    DesignPreset("This alert", "Amount", "tag", "text", "alert", "{event.data.amount}"),
    DesignPreset("This alert", "Their message", "chat", "text", "alert", "{event.data.message}",
                 style={"fontSize": "32px", "fontWeight": "normal"}),
    DesignPreset(ACTIVE, "Live value", "bolt", "text", "", "[Followers this stream]"),
    DesignPreset(ACTIVE, "Goal bar", "flag", "goal",
                 goal={"variable": "Followers this stream", "label": "Goal: {value} / {target}"}),
    DesignPreset(ACTIVE, "Recent names", "view_carousel", "latestTicker", ticker_variable="Follows"),
    DesignPreset(ACTIVE, "List", "view_list", "eventList", "always"),
    _value("Latest follower", "Latest follower: {session.twitch.follower-latest.name}"),
    _value("Latest sub", "Latest sub: {session.twitch.subscriber-latest.name}"),
    _value("Latest cheer",
           "Latest cheer: {session.twitch.cheer-latest.name} ({session.twitch.cheer-latest.amount} bits)"),
    _value("Latest raid", "Latest raid: {session.twitch.raid-latest.name} ({session.twitch.raid-latest.amount})"),
    _value("Latest tip", "Latest tip: {session.twitch.tip-latest.name} ({session.twitch.tip-latest.amount})"),
    _value("Followers this stream", "Followers today: {session.twitch.follower-session.count}"),
    _value("Subs this stream", "Subs today: {session.twitch.subscriber-session.count}"),
    _value("Top cheerer", "Top cheerer: {session.twitch.cheer-session-top-donator.name}"),
    _value("Followers in all", "Followers: {session.twitch.follower-total.count}"),
    _goal("Follower goal", "Followers this stream"),
    _goal("Sub goal", "Subs this stream"),
    _goal("Bit goal", "Bits this stream"),
    _goal("Tip goal", value="tip-session.amount"),
    _goal("Follower goal this month", "Followers this month"),
    _recent("Recent followers", "Follows"),
    _recent("Recent subs", "Subs"),
    _recent("Recent cheers", "Cheers"),
    _recent("Recent raiders", "Raids"),
    _recent("Recent tips", kind="tip"),
    DesignPreset(EXAMPLES + "lists", "Event history", "view_list", "eventList", "always",
                 events=("follower", "subscriber", "communityGiftPurchase", "cheer", "raid", "tip")),
    DesignPreset(EXAMPLES + "lists", "Chat history", "forum", "eventList", "always", events=("message",),
                 look="chat", settings={"newest": "bottom", "count": 15, "enter": "slide"}),
    DesignPreset(EXAMPLES + "lists", "Follower list", "group_add", "eventList", "always", events=("follower",),
                 size=(400, 500)),
)
