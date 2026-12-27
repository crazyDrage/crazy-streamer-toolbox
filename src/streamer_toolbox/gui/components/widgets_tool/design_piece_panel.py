from collections.abc import Awaitable, Callable
from typing import Any

from nicegui import ui

from streamer_toolbox.core.event_types.event_type import EventType
from streamer_toolbox.core.widgets.design_values import DesignValues
from streamer_toolbox.core.widgets.element_design import (ANIMATIONS_IN, ANIMATIONS_OUT, KINDS, REACTIONS,
                                                          ElementDesign)
from streamer_toolbox.core.widgets.element_settings import _number
from streamer_toolbox.gui.components.font_picker import FontPicker
from streamer_toolbox.gui.components.widgets_tool.design_live_panel import DesignLivePanel
from streamer_toolbox.gui.components.widgets_tool.emoji_help import EMOJI_HELP

FIELD = "outlined dense options-dense"
SHADOW = "2px 2px 4px #000000"
OUTLINE = "3px #000000"
# where the align buttons put a piece on the canvas (widget_designer.js align)
ALIGN = (("align_horizontal_left", "To the left edge", "left"),
         ("align_horizontal_center", "In the middle, across", "center"),
         ("align_horizontal_right", "To the right edge", "right"),
         ("align_vertical_top", "To the top", "top"), ("align_vertical_center", "In the middle, up and down", "middle"),
         ("align_vertical_bottom", "To the bottom", "bottom"))
# an alert layer's event → its name in the editor
EVENT_NAMES = {"follower": "Follow", "subscriber": "Sub", "communityGiftPurchase": "Gifted subs",
               "cheer": "Cheer", "raid": "Raid", "tip": "Tip"}

# change(key, what, whole=False): `what` changes the design; the key groups a run of changes into one undo step
# (typing); whole: the panel is drawn again too
Change = Callable[..., None]


class DesignPiecePanel:
    """The settings of the piece picked in the widget editor (WidgetDesigner): its text and the values in it,
    its file, look, place and how it moves; a shape's colours, a goal bar's and a ticker's settings
    (DesignLivePanel), an event list's (DesignListPanel, through `list_panel`). Each change goes through
    `change`, which redraws the canvas and saves; the panel itself is drawn again only when another piece is
    picked or an event is added to "When an event comes"."""

    def __init__(self, design: ElementDesign, layer: int, name: str, change: Change,
                 pick_file: Callable[[], Awaitable[None]], upload: Callable[[Any], Awaitable[None]],
                 try_reaction: Callable[[list[str]], None], align: Callable[[str], None],
                 list_panel: Callable[[], None] | None = None,
                 event_types: Callable[[], list[EventType]] = lambda: [],
                 named: Callable[[], dict[str, Any]] = lambda: {},
                 alerts: Callable[[], dict[str, str]] = lambda: {}) -> None:
        self._design = design
        self._layer = layer
        self._name = name
        self._change = change
        self._pick_file = pick_file
        self._upload = upload
        self._try = try_reaction
        self._align = align
        self._list_panel = list_panel
        self._event_types = event_types  # Overlay → Events: what "When an event comes" offers (his 12-11)
        self._named = named  # the variables with a name in texts, {name: value}: what "Add a value" offers
        self._alerts = alerts  # the Alerts tool's alerts, {id: name}: what an Alert piece offers (his round 105)

    def build(self) -> None:
        piece = self._design.piece(self._layer, self._name)
        kind = piece.get("type")
        alert = bool(self._design.event_of(self._layer))
        ui.label(KINDS.get(kind, str(kind))).classes("text-xs uppercase opacity-60")
        ui.input("Name", value=self._name).props(FIELD).classes("w-full") \
            .on("blur", lambda e: self._rename(e.sender.value)) \
            .on("keydown.enter", lambda e: self._rename(e.sender.value))
        live = DesignLivePanel(self._design, self._layer, self._name, self._set, self._named)
        if kind == "text" or (kind == "latestTicker" and self._design.ticker(self._layer, self._name) is None):
            self._words(alert)
        if kind == "latestTicker":
            live.ticker()
        if kind == "goal":
            live.goal()
        if kind in ("text", "latestTicker", "goal"):
            self._look(kind)
        if kind == "shape":
            self._shape()
        if kind == "eventList" and self._list_panel:
            self._list_panel()
        if kind == "alert":
            live.alert(self._alerts())
        if kind in ("image", "video", "audio"):
            self._file(kind)
        if kind in ("video", "audio"):
            ui.label("Volume").classes("text-xs opacity-70")
            ui.slider(min=0, max=100, step=5, value=round(float(piece.get("volume", 1)) * 100),
                      on_change=lambda e: self._set("volume", lambda d: d.set_volume(self._layer, self._name,
                                                                                    e.value / 100))) \
                .props("label")
        if kind == "audio" and alert:
            ui.number("Starts after (seconds)", value=float(piece.get("delaySeconds") or 0), min=0, step=0.1,
                      on_change=lambda e: self._set("delay", lambda d: d.set_delay(self._layer, self._name,
                                                                                  e.value or 0))) \
                .props(FIELD).classes("w-full")
        if kind != "audio":
            self._place(kind)
        ui.switch("Hidden until a box shows it", value=self._design.hidden(self._layer, self._name),
                  on_change=lambda e: self._set("hidden", lambda d: d.set_hidden(self._layer, self._name, e.value))) \
            .tooltip("The flow box Widget item shows or hides a piece by its name (e.g. the heart rate when its "
                     "monitor connects). Here it still shows, to work on it")
        if alert and kind != "audio":
            self._animation()
        elif not alert and kind not in ("eventList", "alert"):  # they show events already: no reaction
            self._reaction()

    def _set(self, key: str, what: Callable[[ElementDesign], Any]) -> None:
        self._change(f"{self._layer}/{self._name}/{key}", what)

    def _style(self, key: str, **style: Any) -> None:
        self._set(key, lambda d: d.set_style(self._layer, self._name, **style))

    def _rename(self, new: str) -> None:
        if new.strip() and new.strip() != self._name:
            self._change("rename", lambda d: d.rename(self._layer, self._name, new))

    def _words(self, alert: bool) -> None:
        box = ui.textarea("Text", value=DesignValues.to_words(self._design.text(self._layer, self._name)),
                          on_change=lambda e: self._set("text", lambda d: d.set_text(
                              self._layer, self._name, DesignValues.to_codes(e.value or "")))) \
            .props(FIELD + " autogrow").classes("w-full")

        async def add_value() -> None:
            name = await self._pick_value(alert)
            if name:
                box.set_value((box.value or "").rstrip(" ") + f" [{name}]")
        # his 12-11: a button, with the variables (by their name in texts) to pick from
        ui.button("Add a value", icon="data_object", on_click=add_value).props("flat dense no-caps") \
            .tooltip("A value shows as [its name] in the text and is filled in on stream; {name} works too")
        if alert:
            self._emoji()

    async def _pick_value(self, alert: bool) -> str | None:
        """The Add a value window: the variables with a name in texts (they update the text when they change), the
        event's own values for an alert or an Update text reaction, and the values of before."""
        variables = self._named()
        event_values = [name for name, _ in DesignValues.names(True)[:4]] if alert else []
        kinds = {k.name: k for k in self._event_types()}
        event_values += [v.name for entry in self._design.reactions(self._layer, self._name) if entry["update"]
                         and entry["type"] in kinds for v in kinds[entry["type"]].values]
        older = [name for name, _ in DesignValues.names(False) if name.casefold() not in
                 {n.casefold() for n in variables}]
        with ui.dialog() as dialog, ui.card().classes("w-[480px] max-w-[96vw] gap-2"):
            ui.label("Add a value").classes("text-lg font-semibold")
            search = ui.input(placeholder="Search").props("dense outlined clearable autofocus").classes("w-full")

            @ui.refreshable
            def choices() -> None:
                wanted = (search.value or "").casefold()
                with ui.scroll_area().classes("w-full h-[50vh]"):
                    for title, names, values in (("The event's values", list(dict.fromkeys(event_values)), {}),
                                                 ("Variables", sorted(variables, key=str.casefold), variables),
                                                 ("Values of before", older, {})):
                        shown = [n for n in names if wanted in n.casefold()]
                        if not shown:
                            continue
                        ui.label(title).classes("text-xs uppercase opacity-60 pt-2")
                        for name in shown:
                            value = values.get(name, "")
                            with ui.item(on_click=lambda n=name: dialog.submit(n)).props("clickable dense"):
                                with ui.item_section():
                                    ui.item_label(f"[{name}]")
                                    if name in values:
                                        ui.item_label(str(value)[:60] or "(empty)").props("caption")
                    if not variables:
                        ui.label("A variable shows here once it has a name in texts (Variables → Change).") \
                            .classes("text-xs opacity-60 pt-2")
            choices()
            search.on_value_change(choices.refresh)
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
        picked = await dialog
        dialog.delete()
        return picked

    def _emoji(self) -> None:
        """His 11-16: an alert's text shows the words of the event's emoji dictionary as their pictures."""
        now = self._design.emoji(self._layer, self._name)
        with ui.row().classes("w-full no-wrap items-center gap-2"):
            ui.select(sorted({"", "emoji_dict", now["dict"]}), value=now["dict"], label="Emoji dictionary",
                      new_value_mode="add-unique",
                      on_change=lambda e: self._set("emoji", lambda d: d.set_emoji(
                          self._layer, self._name, dict=e.value or ""))) \
                .props(FIELD + " use-input clearable").classes("flex-1 min-w-0") \
                .tooltip("The event's value that holds the emoji dictionary (emoji_dict); type another name")
            ui.number("Emoji size", value=now["size"] or None, min=0, step=1, suffix="px",
                      on_change=lambda e: self._set("emoji_size", lambda d: d.set_emoji(
                          self._layer, self._name, size=e.value or 0))) \
                .props(FIELD + " clearable").classes("w-28").tooltip("Empty: as high as the words")
        with ui.expansion("How the emoji dictionary works", icon="info").classes("w-full text-xs") \
                .props("dense header-class='px-0 text-xs opacity-70'"):
            ui.markdown(EMOJI_HELP).classes("text-xs")

    def _look(self, kind: str) -> None:
        piece = self._design.piece(self._layer, self._name)
        style, highlight = piece.get("style") or {}, piece.get("highlightedStyle") or {}
        if kind != "text":
            ui.label("The words").classes("text-sm font-semibold pt-1")
        with ui.row().classes("w-full no-wrap gap-2"):
            FontPicker.build(str(style.get("fontFamily") or "Arial"),
                             lambda value: self._style("font", fontFamily=value or "Arial")) \
                .props(FIELD).classes("flex-1 min-w-0")
            ui.number("Size", value=_number(style.get("fontSize")) or 16, min=1, step=1,
                      on_change=lambda e: e.value and self._style("size", fontSize=f"{e.value}px")) \
                .props(FIELD).classes("w-24")
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.color_input("Colour", value=str(style.get("color") or "#ffffff"),
                           on_change=lambda e: e.value and self._style("color", color=e.value)) \
                .props(FIELD).classes("flex-1 min-w-0")
            if kind != "goal":
                ui.color_input("Names' colour" if kind == "latestTicker" else "Values' colour",
                               value=str(highlight.get("color") or style.get("color") or "#ffffff"),
                               on_change=lambda e: e.value and self._set("highlight", lambda d: d.set_highlight(
                                   self._layer, self._name, e.value))) \
                    .props(FIELD).classes("flex-1 min-w-0").tooltip("The colour of the filled-in values")
        with ui.row().classes("w-full items-center gap-x-3 gap-y-1"):
            if kind != "goal":  # a goal bar's words are in its middle
                ui.toggle({"left": "Left", "center": "Middle", "right": "Right"},
                          value=str(style.get("textAlign") or "left"),
                          on_change=lambda e: self._style("align", textAlign=e.value)).props("dense no-caps")
            ui.switch("Bold", value=str(style.get("fontWeight") or "") in ("bold", "700", "800", "900"),
                      on_change=lambda e: self._style("bold", fontWeight="bold" if e.value else "normal")) \
                .props("dense")
            ui.switch("Shadow", value=bool(style.get("textShadow")),
                      on_change=lambda e: self._style("shadow", textShadow=SHADOW if e.value else None)) \
                .props("dense")
            ui.switch("Outline", value=bool(style.get("webkitTextStroke")),
                      on_change=lambda e: self._style("outline", webkitTextStroke=OUTLINE if e.value else None,
                                                      paintOrder="stroke fill" if e.value else None)) \
                .props("dense")

    def _file(self, kind: str) -> None:
        file = self._design.file(self._layer, self._name)
        ui.label(file or "No file yet").classes("font-mono text-xs break-all" + ("" if file else " opacity-60"))
        with ui.row().classes("w-full items-center gap-2"):
            ui.button("Pick a file on the PC", icon="folder_open", on_click=self._pick_file) \
                .props("no-caps outline dense")
        accept = {"image": "image/*", "video": "video/webm,video/mp4", "audio": "audio/*"}[kind]
        ui.upload(on_upload=self._upload, auto_upload=True, max_files=1) \
            .props(f'accept="{accept}" flat bordered dense label="Or from this device: + or drop it here"') \
            .classes("w-full")
        if kind == "image":
            ui.label("A GIF moves on stream as it does here. A video with see-through parts: WebM.") \
                .classes("text-xs opacity-60")

    def _shape(self) -> None:
        style = self._design.piece(self._layer, self._name).get("style") or {}
        border = str(style.get("border") or "").split()
        ui.label("The shape").classes("text-sm font-semibold pt-1")
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.color_input("Colour", value=str(style.get("backgroundColor") or ""),
                           on_change=lambda e: self._style("fill", backgroundColor=e.value or None)) \
                .props(FIELD).classes("flex-1 min-w-0")
            round_ = str(style.get("borderRadius", "")).endswith("%")  # a circle (the add list's): no pixels
            ui.number("Corners", value=None if round_ else _number(style.get("borderRadius")) or 0, min=0, step=2,
                      placeholder="round" if round_ else "",
                      on_change=lambda e: self._style("corners", borderRadius=f"{e.value}px" if e.value else None)) \
                .props(FIELD).classes("w-24").tooltip("How round the corners are (pixels)")
        with ui.row().classes("w-full no-wrap gap-2"):
            line = {"width": _number(border[0]) if border else 0, "color": border[2] if len(border) > 2 else "#ffffff"}

            def set_border(**changes: Any) -> None:
                line.update(changes)
                self._style("border", border=f"{line['width']}px solid {line['color']}" if line["width"] else None)
            ui.number("Border", value=line["width"], min=0, step=1,
                      on_change=lambda e: set_border(width=e.value or 0)).props(FIELD).classes("w-24")
            ui.color_input("Border colour", value=line["color"],
                           on_change=lambda e: e.value and set_border(color=e.value)) \
                .props(FIELD).classes("flex-1 min-w-0")
        ui.switch("Soft shadow", value=bool(style.get("boxShadow")),
                  on_change=lambda e: self._style("glow", boxShadow="0 6px 24px rgba(0, 0, 0, 0.5)" if e.value
                                                  else None)).props("dense")

    def _place(self, kind: str) -> None:
        style = (self._design.piece(self._layer, self._name).get("style") or {})
        ui.label("Place and look").classes("text-sm font-semibold pt-1")
        with ui.row().classes("w-full no-wrap gap-0 justify-between"):
            for icon, tip, how in ALIGN:
                ui.button(icon=icon, on_click=lambda h=how: self._align(h)).props("flat round dense size=sm") \
                    .tooltip(tip)
        sides = (("left", "X"), ("top", "Y"), ("width", "Width")) + ((("height", "Height"),)
                                                                    if kind in ("shape", "goal", "eventList")
                                                                    else ())
        with ui.row().classes("w-full no-wrap gap-2"):
            for side, label in sides:
                ui.number(label, value=_number(style.get(side)), step=1,
                          on_change=lambda e, s=side: e.value is not None and self._style(s, **{s: f"{e.value}px"})) \
                    .props(FIELD).classes("flex-1 min-w-0")
        with ui.row().classes("w-full no-wrap items-center gap-2"):
            ui.label("See-through").classes("text-xs opacity-70 shrink-0")
            opacity = _number(style.get("opacity"))
            ui.slider(min=0, max=100, step=5, value=100 - round((1 if opacity is None else opacity) * 100),
                      on_change=lambda e: self._style("opacity", opacity=None if not e.value
                                                      else str(round(1 - e.value / 100, 2)))) \
                .props("label").classes("flex-1")
            ui.number("Turn (°)", value=_degrees(style.get("rotate")), step=1,
                      on_change=lambda e: self._style("rotate", rotate=f"{e.value}deg" if e.value else None)) \
                .props(FIELD).classes("w-24")

    def _animation(self) -> None:
        now = self._design.animation(self._layer, self._name)

        def set_(key: str, value: Any) -> None:
            self._set(f"anim/{key}", lambda d: d.set_animation(self._layer, self._name, **{key: value}))
        ui.label("When the alert plays").classes("text-sm font-semibold pt-1")
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.select(ANIMATIONS_IN, value=now["in"], label="Comes in",
                      on_change=lambda e: set_("in", e.value)).props(FIELD).classes("flex-1 min-w-0")
            ui.number("Seconds", value=now["in_seconds"], min=0, max=10, step=0.1,
                      on_change=lambda e: set_("in_seconds", e.value or 0)).props(FIELD).classes("w-24")
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.number("After (s)", value=now["delay"], min=0, step=0.1,
                      on_change=lambda e: set_("delay", e.value or 0)).props(FIELD).classes("flex-1 min-w-0") \
                .tooltip("It comes in this long after the alert starts")
            ui.number("Stays (s)", value=now["stays"], min=0, step=0.5,
                      on_change=lambda e: set_("stays", e.value or 0)).props(FIELD).classes("flex-1 min-w-0") \
                .tooltip("0 for a video: as long as the video runs")
        with ui.row().classes("w-full no-wrap gap-2"):
            ui.select(ANIMATIONS_OUT, value=now["out"], label="Goes out",
                      on_change=lambda e: set_("out", e.value)).props(FIELD).classes("flex-1 min-w-0")
            ui.number("Seconds", value=now["out_seconds"], min=0, max=10, step=0.1,
                      on_change=lambda e: set_("out_seconds", e.value or 0)).props(FIELD).classes("w-24")

    def _reaction(self) -> None:
        reactions = self._design.reactions(self._layer, self._name)
        kinds = {k.name: k for k in self._event_types()}
        texts = self._design.piece(self._layer, self._name).get("type") in ("text", "latestTicker")

        def save(whole: bool = False) -> None:
            listeners = {t: kinds[t].listener for t in kinds}
            values = {t: [n for v in kinds[t].values for n in (v.name, *v.also_known_as)] for t in kinds}
            self._change(f"{self._layer}/{self._name}/react" + ("/on" if whole else ""),
                         lambda d: d.set_reactions(self._layer, self._name, reactions, listeners, values), whole=whole)

        def pick(types: list[str]) -> None:
            had = {entry["type"]: entry for entry in reactions}
            reactions[:] = [had.get(t) or {"type": t, "animation": "pop", "seconds": 0.8, "update": texts}
                            for t in types]
            save(whole=True)  # a block for each event: the panel is drawn again

        def set_(entry: dict[str, Any], **changes: Any) -> None:
            entry.update(changes)
            save()
        ui.label("When an event comes").classes("text-sm font-semibold pt-1")
        # his 12-11: every event of the toolbox (Overlay → Events), not only the alerts' ones; each its own reaction
        types = [entry["type"] for entry in reactions]
        options = sorted(set(kinds) | set(types), key=str.casefold)
        ui.select(options, value=types, multiple=True, label="On", with_input=True,
                  on_change=lambda e: pick(list(e.value or []))).props(FIELD + " use-chips") \
            .classes("w-full").tooltip("Overlay → Events: e.g. the latest follower's name pops on follow, the heart "
                                       "rate text updates on heart_rate")
        for entry in reactions:
            with ui.column().classes("w-full gap-1 pl-2 border-l-2 border-gray-400"):
                with ui.row().classes("w-full no-wrap items-center gap-2"):
                    ui.label(entry["type"]).classes("text-sm font-medium flex-1 min-w-0 truncate")
                    ui.button(icon="play_arrow", on_click=lambda e=entry: self._try([e["type"]])) \
                        .props("flat round dense").tooltip("Try it: a test event in the preview")
                if texts:
                    ui.switch("Update text (the event's values: [bpm], [user], ...)", value=entry["update"],
                              on_change=lambda e, it=entry: set_(it, update=bool(e.value))) \
                        .tooltip("The text is filled again with this event's own values each time it comes")
                with ui.row().classes("w-full no-wrap items-center gap-2"):
                    ui.select(REACTIONS, value=entry["animation"], label="It does",
                              on_change=lambda e, it=entry: set_(it, animation=e.value)) \
                        .props(FIELD).classes("flex-1 min-w-0")
                    ui.number("Seconds", value=entry["seconds"], min=0.1, max=10, step=0.1,
                              on_change=lambda e, it=entry: set_(it, seconds=e.value or 0.8)) \
                        .props(FIELD).classes("w-24")

def _degrees(text: Any) -> float:
    """"15deg" → 15; 0 for nothing or anything else."""
    try:
        return float(str(text or "0").strip().removesuffix("deg"))
    except ValueError:
        return 0
