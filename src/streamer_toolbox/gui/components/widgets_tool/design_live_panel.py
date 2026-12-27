from collections.abc import Callable
from typing import Any

from nicegui import ui

from streamer_toolbox.core.widgets.element_design import GOALS, TICKER_LOOKS, TICKERS, ElementDesign

FIELD = "outlined dense options-dense"
VARIABLE = "var:"  # an option that is a variable (by its name in texts), not the stream data

# set(key, what): `what` changes the design; the key groups a run of changes into one undo step (typing)
Set = Callable[[str, Callable[[ElementDesign], Any]], None]


class DesignLivePanel:
    """The settings of the widget editor's pieces that follow the stream by themselves: a goal bar (what it
    counts, up to where, its words, its colours), a ticker of the recent ones (whose names, how many, how it
    shows them) and an Alert piece (which alert). A goal bar counts a variable and a ticker names a list
    variable's entries (his round 105: "the goal should use variables ... we still need to support all
    variables"), by their name in texts: those reach the widget; the stream data's counts stay offered. Part of
    DesignPiecePanel; the look of the words (font, size, colour) is the panel's."""

    def __init__(self, design: ElementDesign, layer: int, name: str, set_: Set,
                 named: Callable[[], dict[str, Any]] = lambda: {}) -> None:
        self._named = named  # the variables with a name in texts, {name: value}
        self._design = design
        self._layer = layer
        self._name = name
        self._set = set_

    def goal(self) -> None:
        now = self._design.goal(self._layer, self._name)
        piece = self._design.piece(self._layer, self._name)

        def set_(key: str, value: Any) -> None:
            self._set(f"goal/{key}", lambda d: d.set_goal(self._layer, self._name, **{key: value}))
        def counts(picked: str) -> None:
            if picked.startswith(VARIABLE):
                set_("variable", picked[len(VARIABLE):])
            elif picked:
                self._set("goal/value", lambda d: d.set_goal(self._layer, self._name, variable="", value=picked))
        numbers = sorted((n for n, v in self._named().items() if isinstance(v, (int, float)) and
                          not isinstance(v, bool)), key=str.casefold)
        options = {**{VARIABLE + n: n for n in numbers}, **{k: f"{v} (stream data)" for k, v in GOALS.items()}}
        picked = VARIABLE + now["variable"] if now["variable"] else now["value"]
        if picked not in options:
            options[picked] = f"{now['variable']} (no number variable with this name in texts)"
        ui.label("The goal").classes("text-sm font-semibold pt-1")
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.select(options, value=picked, label="Counts", with_input=True,
                      on_change=lambda e: e.value and counts(e.value)).props(FIELD).classes("flex-1 min-w-0") \
                .tooltip("A variable (Variables page: one with a number and a name in texts), or the toolbox's "
                         "own stream data")
            ui.number("Goal", value=now["target"], min=1, step=1,
                      on_change=lambda e: e.value and set_("target", e.value)).props(FIELD).classes("w-28")
        ui.input("Words on it", value=now["label"],
                 on_change=lambda e: set_("label", e.value or "")).props(FIELD).classes("w-full") \
            .tooltip("{value} is the count, {target} the goal, {percent} how far it is")
        ui.label("{value} = the count, {target} = the goal, {percent} = how far. A new stream starts the "
                 "\"this stream\" ones at 0.").classes("text-xs opacity-60")
        style, fill = piece.get("style") or {}, piece.get("fillStyle") or {}
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.color_input("Reached", value=str(fill.get("backgroundColor") or "#9146ff"),
                           on_change=lambda e: e.value and self._set("fill", lambda d: d.set_fill(
                               self._layer, self._name, e.value))) \
                .props(FIELD).classes("flex-1 min-w-0")
            ui.color_input("To go", value=str(style.get("backgroundColor") or ""),
                           on_change=lambda e: self._set("back", lambda d: d.set_style(
                               self._layer, self._name, backgroundColor=e.value or None))) \
                .props(FIELD).classes("flex-1 min-w-0")

    def ticker(self) -> None:
        now = self._design.ticker(self._layer, self._name)
        if now is None:
            ui.label("A ticker from StreamElements: its text says whose names it shows.") \
                .classes("text-xs opacity-60")
            return

        def set_(key: str, value: Any) -> None:
            self._set(f"ticker/{key}", lambda d: d.set_ticker(self._layer, self._name, **{key: value}))
        def whose(picked: str) -> None:
            if picked.startswith(VARIABLE):
                set_("variable", picked[len(VARIABLE):])
            elif picked:
                self._set("ticker/kind", lambda d: d.set_ticker(self._layer, self._name, variable="", kind=picked))
        lists = sorted((n for n, v in self._named().items() if isinstance(v, list)), key=str.casefold)
        options = {**{VARIABLE + n: n for n in lists}, **{k: f"{v} (stream data)" for k, v in TICKERS.items()}}
        picked = VARIABLE + now["variable"] if now["variable"] else now["kind"]
        if picked not in options:
            options[picked] = f"{now['variable']} (no list variable with this name in texts)"
        ui.label("Whose names").classes("text-sm font-semibold pt-1")
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.select(options, value=picked, label="The recent", with_input=True,
                      on_change=lambda e: e.value and whose(e.value)).props(FIELD).classes("flex-1 min-w-0") \
                .tooltip("A list variable (e.g. Follows of twitch_variables: its entries' user and amount), or "
                         "the toolbox's own stream data")
            ui.number("How many", value=now["count"], min=1, max=25, step=1,
                      on_change=lambda e: e.value and set_("count", e.value)).props(FIELD).classes("w-28")
        with ui.row().classes("w-full no-wrap items-center gap-2"):
            ui.select(TICKER_LOOKS, value=now["look"], label="Shows them",
                      on_change=lambda e: e.value and set_("look", e.value)).props(FIELD).classes("flex-1 min-w-0")
            ui.switch("Amount", value=now["amount"], on_change=lambda e: set_("amount", e.value)).props("dense") \
                .tooltip("Bits, months, viewers or the tip after the name")
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.input("Between them", value=now["between"],
                     on_change=lambda e: set_("between", e.value or "")).props(FIELD).classes("flex-1 min-w-0")
            ui.number("One round (s)", value=now["seconds"], min=1, step=1,
                      on_change=lambda e: e.value and set_("seconds", e.value)).props(FIELD).classes("w-28") \
                .tooltip("When it runs along: how long the names take to go by once")

    def alert(self, alerts: dict[str, str]) -> None:
        """Which of the Alerts tool's alerts the piece shows (his round 105: "an alert one, where we can add alerts
        like Follow"). It plays there when the alert plays, shrunk into the piece's box like the whole screen."""
        now = self._design.alert(self._layer, self._name)
        options = dict(alerts)
        if now and now not in options:
            options[now] = f"{now} (gone)"
        ui.label("The alert").classes("text-sm font-semibold pt-1")
        ui.select(options, value=now or None, label="Shows the alert", with_input=True,
                  on_change=lambda e: self._set("alert", lambda d: d.set_alert(self._layer, self._name,
                                                                               e.value or ""))) \
            .props(FIELD).classes("w-full")
        ui.label("It plays here when that alert plays (Overlay → Alerts), as it looks there, shrunk into this box "
                 "(the box is the whole screen: keep it 16:9). The Alerts Browser source shows it too: use one "
                 "or the other.").classes("text-xs opacity-60")
