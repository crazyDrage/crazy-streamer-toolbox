import json
import uuid
from pathlib import PureWindowsPath
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

from nicegui import Client, app, context, ui

from streamer_toolbox.core.alerts.boxes.alert_box import PICTURE_TYPES
from streamer_toolbox.core.alerts.alert_item import ALIGNS, KINDS as ITEM_KINDS, AlertItem
from streamer_toolbox.core.alerts.alert_look import ANIMATIONS_IN, ANIMATIONS_OUT, PLACES, AlertLook
from streamer_toolbox.core.alerts.alert_input import KINDS
from streamer_toolbox.core.alerts.alert_queue import AlertQueue
from streamer_toolbox.core.alerts.alert_rule import AlertRule
from streamer_toolbox.core.alerts.animation_step import AnimationStep
from streamer_toolbox.core.alerts.alert_store import AlertStore
from streamer_toolbox.core.alerts.alert_variation import AlertVariation
from streamer_toolbox.core.event_types.event_type_store import EventTypeStore
from streamer_toolbox.core.event_types.event_users import EventUsers
from streamer_toolbox.core.files.file_types import AUDIO_TYPES, IMAGE_TYPES, VIDEO_TYPES
from streamer_toolbox.gui.components.font_picker import FontPicker
from streamer_toolbox.gui.components.file_dialog import FileDialog
from streamer_toolbox.gui.components.split_panes import SplitPanes

FIELD = "outlined dense options-dense"
CLOSED_KEY = "alert_editor_closed"  # app.storage.general: the parts of the settings he folded
PIXELS_KEY = "alert_editor_pixels"  # app.storage.general: X / Y shown in pixels instead of percent (round 106)
CANVAS = (1920, 1080)  # the alert canvas: percent of it ↔ pixels
DRAG_CSS = """
.tb-alert-item.tb-dragging { opacity: 0.4; }
.tb-alert-item.tb-drop-here { box-shadow: 0 -4px 0 0 var(--q-primary); background: rgba(127, 127, 127, 0.12); }
"""
PANES_KEY = "alert_editor_panes"  # app.storage.general: which side of the page shows (SplitPanes)
FILE_TYPES = {"picture": IMAGE_TYPES, "video": tuple(t for t in VIDEO_TYPES if t != ".gif"), "sound": AUDIO_TYPES}


class AlertEditor:
    """Everything about one alert, on a page of its own (his round 73: no popup; /overlays?show=alerts&alert=<id>).
    Either side can be hidden (SplitPanes). On the left the alert as it will be on stream (a frame of the
    overlay page in edit mode: it stays; the list of items is dragged across the screen, an item in free
    position on its own, a picture's corner makes it higher or lower). On the right its settings: how long and
    how loud, its items (his round 104: text, picture / gif, video, sound; in a list he adds to, takes from and
    puts in order with the arrows or by dragging; each in the list or in free position), its animation (a ready
    one or its own steps), what a text without its own size, colour and font has, the smallest amount and the
    bigger alerts from an amount. Each part folds (his round 85). Play shows it once with its animation. On top:
    its name and its event (his round 78). Every change is saved at once and seen at once; on_change() after
    each, on_delete() when it was deleted."""

    def __init__(self, store: AlertStore, queue: AlertQueue, events: EventTypeStore, users: EventUsers, id_: str,
                 on_change: Callable[[], None] = lambda: None, on_delete: Callable[[], None] = lambda: None) -> None:
        self._store = store
        self._queue = queue
        self._events = events
        self._users = users
        self._id = id_
        self._on_change = on_change
        self._on_delete = on_delete
        self._heading: ui.label | None = None
        self._frame = f"look_{uuid.uuid4().hex[:8]}"
        self._client: Client | None = None  # the page the window is on, see _send
        self._folded: set[int] = set()  # the items whose settings are folded (by their place)
        self._dragging: int | None = None  # the item whose handle is being dragged to another place

    @property
    def _rule(self) -> AlertRule:
        return self._store.get(self._id)

    def build(self) -> None:
        self._client = context.client
        ui.add_css(DRAG_CSS)
        panes = SplitPanes(PANES_KEY, "Preview", "Settings")
        with ui.row().classes("items-center w-full gap-2"):
            self._heading = ui.label(self._rule.title).classes("text-lg font-semibold flex-1 min-w-0 break-words")
            panes.toggles()
        with panes.left():
            with ui.element("div").classes("w-full rounded overflow-hidden border border-gray-500/30") \
                    .style("aspect-ratio: 16 / 9; background: repeating-conic-gradient(#2a2a2a 0% 25%, "
                           "#1c1c1c 0% 50%) 0 0 / 24px 24px"):
                ui.element("iframe").props(f"id={self._frame} src=/overlay/alerts?edit=1") \
                    .style("width: 100%; height: 100%; border: 0; display: block; color-scheme: light")
            with ui.row().classes("items-center gap-2"):
                ui.button("Play", icon="play_arrow", on_click=lambda: self._send("play")) \
                    .props("no-caps unelevated").tooltip("Shows it once, with its animation and sound")
                ui.button("Set to center", icon="center_focus_strong", on_click=self._center) \
                    .props("no-caps outline").tooltip("The alert back in the middle of the screen (also when it "
                                                      "was dragged out of the frame)")
                ui.button("Back to the start look", icon="restart_alt", on_click=self._reset) \
                    .props("no-caps flat").tooltip("Places, animations, sizes, colours and fonts as they were "
                                                   "at the start; the items' words and files stay")
            ui.label("Drag the list of items to move it on the screen, also out of it. An item in free position "
                     "has a dashed box: drag it to where it fits, and a text's side bar to make it as wide as "
                     "the box it should fill (its words wrap there). The round handle on a picture's corner "
                     "makes it higher or lower. Click the list or a free item, then the arrow keys move it one "
                     "pixel (Shift: ten). The name, amount and message here are examples.") \
                .classes("text-xs opacity-60")
        with panes.right():
            with ui.column().classes("w-full gap-2 max-h-[78vh] overflow-y-auto pr-1"):
                self._options()
            ui.button("Delete this alert", icon="delete", on_click=self._delete) \
                .props("no-caps flat color=negative")
        ui.on(f"{self._frame}_ready", lambda: self._send("hold"))
        ui.on(f"{self._frame}_item", lambda e: self._moved(e.args))
        ui.on(f"{self._frame}_spot", lambda e: self._placed(e.args))
        ui.on(f"{self._frame}_size", lambda e: self._sized(e.args))
        ui.on(f"{self._frame}_width", lambda e: self._widened(e.args))
        ui.run_javascript(f"""
            window.addEventListener("message", event => {{
                const frame = document.getElementById("{self._frame}");
                if (!frame || event.source !== frame.contentWindow || !event.data) return;
                if (event.data.type === "toolbox_alert_ready") emitEvent("{self._frame}_ready", {{}});
                if (event.data.type === "toolbox_alert_item")
                    emitEvent("{self._frame}_item", {{index: event.data.index, x: event.data.x, y: event.data.y}});
                if (event.data.type === "toolbox_alert_spot")
                    emitEvent("{self._frame}_spot", {{x: event.data.x, y: event.data.y}});
                if (event.data.type === "toolbox_alert_item_size")
                    emitEvent("{self._frame}_size", {{index: event.data.index, size: event.data.size}});
                if (event.data.type === "toolbox_alert_width")
                    emitEvent("{self._frame}_width", {{index: event.data.index, width: event.data.width}});
            }});""")
        ui.timer(1.0, lambda: self._send("hold"), once=True)  # if the frame was ready before we listened

    # ---- the settings ----

    @ui.refreshable_method
    def _options(self) -> None:
        """Every part folds (his round 85: "close every part, so we can focus on the part we want to edit"); what
        is folded stays so. No Advanced switch any more: everything shows (his round 85)."""
        rule, look = self._rule, self._rule.look
        with self._part("Name and event"):
            ui.input("Name", value=rule.name, on_change=lambda e: self._rename(e.value or "")) \
                .props(FIELD + " debounce=400").classes("w-full")
            self._inputs()

        with self._part("How long and how loud"):
            with ui.row().classes("no-wrap gap-2 w-full"):
                ui.number("Seconds", value=rule.seconds, min=0.5, max=120, step=0.5,
                          on_change=lambda e: self._change_rule(seconds=_number(e.value, 5))) \
                    .props(FIELD).classes("flex-1")
                ui.number("Volume (0 to 1)", value=rule.volume, min=0, max=1, step=0.1,
                          on_change=lambda e: self._change_rule(volume=_number(e.value, 0))) \
                    .props(FIELD).classes("flex-1")

        with self._part("Alert items"):
            ui.label("What the alert shows and plays, in this order. Put them in order with the arrows or drag "
                     "them by the handle. Items stack like a list where the alert is on the screen; an item in "
                     "free position goes anywhere on the screen (drag it in the preview), e.g. a text in its box "
                     "on a picture that is a card.").classes("text-xs opacity-60")
            ui.label("Filled in: " + (", ".join("{" + i.name + "}" for i in rule.inputs) or "nothing (no inputs)")) \
                .classes("text-xs opacity-60 -mt-1")
            for index, item in enumerate(rule.items):
                self._item(index, item, len(rule.items))
            if not rule.items:
                ui.label("No items: this alert shows nothing.").classes("text-xs opacity-60")
            with ui.dropdown_button("Add an item", icon="add", auto_close=True).props("no-caps outline dense"):
                for kind, title in ITEM_KINDS.items():
                    ui.item(title, on_click=lambda k=kind: self._add_item(k))

        with self._part("Animation"):
            ui.select(PLACES, value=look.place, label="Where the list is on the screen",
                      on_change=lambda e: self._change_look(place=e.value)).props(FIELD).classes("w-full")
            if look.place == "free":
                self._spot_fields("The list's middle", look.screen_x, look.screen_y, self._list_spot)
            with ui.row().classes("no-wrap gap-2 w-full"):
                ui.select(ANIMATIONS_IN, value=look.animation_in, label="How it comes in",
                          on_change=lambda e: self._pick_animation(e.value)).props(FIELD).classes("flex-1")
                ui.select(ANIMATIONS_OUT, value=look.animation_out, label="How it goes out",
                          on_change=lambda e: self._change_look(animation_out=e.value)).props(FIELD).classes("flex-1")
            ui.number("Animation seconds", value=look.animation_seconds, min=0, max=3, step=0.1,
                      on_change=lambda e: self._change_look(animation_seconds=_number(e.value, 0.4))) \
                .props(FIELD).classes("w-full").tooltip("How long a ready animation takes (also the way out)")
            if look.custom:
                self._steps()

        with self._part("Text defaults"):
            ui.label("For a text item without its own size, colour or font. Empty colours and font = the "
                     "overlay's own (white, purple names).").classes("text-xs opacity-60")
            with ui.row().classes("no-wrap gap-2 w-full"):
                ui.number("Text size", value=look.text_size, min=10, max=200, step=2,
                          on_change=lambda e: self._change_look(text_size=_number(e.value, 44))) \
                    .props(FIELD).classes("flex-1").tooltip("Pixels, on a 1080 high canvas")
                ui.color_input("Text colour", value=look.text_color,
                               on_change=lambda e: self._change_look(text_color=e.value or "")) \
                    .props(FIELD + " clearable").classes("flex-1")
                ui.color_input("Name colour", value=look.accent_color,
                               on_change=lambda e: self._change_look(accent_color=e.value or "")) \
                    .props(FIELD + " clearable").classes("flex-1") \
                    .tooltip("The viewer's name and the amount in a text")
            FontPicker.build(look.font, lambda value: self._change_look(font=value), empty="The overlay's own") \
                .props(FIELD).classes("w-full")

        if rule.has_amount:
            with self._part("Amounts"):
                ui.number("Only from (smallest amount that gets an alert)", value=rule.minimum, min=0, step=1,
                          on_change=lambda e: self._change_rule(minimum=int(_number(e.value, 0)))) \
                    .props(FIELD).classes("w-full")
                self._variations()

    @contextmanager
    def _part(self, title: str) -> Iterator[None]:
        """One part of the settings that folds; whether it is folded is kept for every alert (CLOSED_KEY)."""
        closed = app.storage.general.get(CLOSED_KEY, [])
        with ui.expansion(value=title not in closed, on_value_change=lambda e: self._fold(title, e.value)) \
                .props("dense switch-toggle-side").classes("w-full") as fold:
            with fold.add_slot("header"):
                ui.label(title).classes("text-xs font-semibold uppercase tracking-wider text-primary self-center")
            with ui.column().classes("w-full gap-2 pb-2"):
                yield

    @staticmethod
    def _fold(title: str, open_: bool) -> None:
        closed = [t for t in app.storage.general.get(CLOSED_KEY, []) if t != title]
        app.storage.general[CLOSED_KEY] = closed if open_ else [*closed, title]

    @ui.refreshable_method
    def _inputs(self) -> None:
        """Its event (his round 78: alerts pick event types) and one line per value of it: the example Test and
        the preview show, and whether it is the amount. The values themselves are set in Overlay → Events."""
        rule = self._rule
        options = {t.name: t.name for t in self._events.all()}
        if rule.event and rule.event not in options:
            options[rule.event] = f"{rule.event} (gone)"
        ui.select(options, value=rule.event or None, label="It plays on the event",
                  on_change=lambda e: self._pick_event(e.value or "")).props(FIELD).classes("w-full") \
            .tooltip("A flow sends the event (Send box); every alert and widget that uses it gets it")
        ui.label("Its values are filled in as {name} in its words. The example is what Test and this preview "
                 "show.").classes("text-xs opacity-60")
        for index, spec in enumerate(rule.inputs):
            with ui.row().classes("items-center no-wrap gap-2 w-full"):
                ui.label(f"{{{spec.name}}}").classes("font-mono text-sm w-28 shrink-0 truncate") \
                    .tooltip(f"{spec.name}: {KINDS[spec.kind]}")
                ui.input("Example", value=spec.example,
                         on_change=lambda e, i=index: self._change_input(i, example=e.value or "")) \
                    .props(FIELD + " debounce=300").classes("flex-1 min-w-0")
                if spec.kind == "number":
                    ui.checkbox("the amount", value=spec.amount,
                                on_change=lambda e, i=index: self._change_input(i, redraw=True, amount=e.value)) \
                        .props("dense").tooltip("\"Only from\" and the bigger alerts go by this one")
        ui.link("Change the event's values: Overlay → Events", "/overlays?show=events").classes("text-xs")

    def _item(self, index: int, item: AlertItem, count: int) -> None:
        """One item: its head (drag handle, fold, name, free position, up, down, take away) and, unfolded, its
        own settings. The handle is dragged onto another item to take its place."""
        folded = index in self._folded
        with ui.card().props("flat bordered").classes("w-full gap-1 p-2 tb-alert-item") as card:
            # his round 106: "the drag and drop has no visual": the card is the drag picture, it dims while it is
            # dragged and the item it would go to gets a line on top
            card.on("dragover", js_handler="(e) => { e.preventDefault(); "
                    "e.currentTarget.classList.add('tb-drop-here'); }")
            card.on("dragleave", js_handler="(e) => { if (!e.currentTarget.contains(e.relatedTarget)) "
                    "e.currentTarget.classList.remove('tb-drop-here'); }")
            card.on("drop.prevent", lambda: self._drop_on(index),
                    js_handler="(e) => { e.currentTarget.classList.remove('tb-drop-here'); emit(); }")
            with ui.row().classes("items-center no-wrap gap-1 w-full"):
                ui.icon("drag_indicator").classes("cursor-grab opacity-60").props('draggable="true"') \
                    .on("dragstart", lambda: self._start_drag(index),
                        js_handler="(e) => { const card = e.target.closest('.tb-alert-item'); "
                                   "card.classList.add('tb-dragging'); "
                                   "e.dataTransfer.setDragImage(card, 20, 20); emit(); }") \
                    .on("dragend", js_handler="(e) => { document.querySelectorAll('.tb-dragging, .tb-drop-here')"
                                              ".forEach(c => c.classList.remove('tb-dragging', 'tb-drop-here')); }") \
                    .tooltip("Drag onto another item to move it")
                ui.button(icon="chevron_right" if folded else "expand_more",
                          on_click=lambda: self._fold_item(index)) \
                    .props("flat round dense size=sm").tooltip("Show or hide its settings")
                ui.label(item.title).classes("text-sm font-semibold shrink-0")
                ui.label(_short(item)).classes("text-xs opacity-60 flex-1 min-w-0 truncate")
                if item.shows:
                    ui.switch("Free position", value=item.free,
                              on_change=lambda e: self._set_free(index, e.value)).props("dense").classes("mr-1")
                    ui.button(icon="lock" if item.locked else "lock_open",
                              on_click=lambda: self._change_item(index, redraw=True, locked=not item.locked)) \
                        .props("flat round dense" + (" color=warning" if item.locked else "")) \
                        .tooltip("Locked: it can't be dragged or resized in the preview (its fields still change "
                                 "it)" if item.locked else "Lock it, so it doesn't move by accident")
                ui.button(icon="arrow_upward", on_click=lambda: self._move_item(index, index - 1)) \
                    .props("flat round dense" + (" disable" if index == 0 else "")).tooltip("One place up")
                ui.button(icon="arrow_downward", on_click=lambda: self._move_item(index, index + 1)) \
                    .props("flat round dense" + (" disable" if index == count - 1 else "")).tooltip("One place down")
                ui.button(icon="delete", on_click=lambda: self._drop_item(index)) \
                    .props("flat round dense").tooltip("Take this item away")
            if folded:
                return
            if item.free:
                self._spot_fields(f"{item.title}'s spot", item.x, item.y,
                                  lambda x, y: self._change_item(index, redraw=True, x=x, y=y))
            if item.kind == "text":
                self._text_item(index, item)
            else:
                self._file_item(index, item)

    def _text_item(self, index: int, item: AlertItem) -> None:
        """A text item's words, font, size, colour, outline (his round 104), most lines; free: where its spot is
        on it and how wide it may be."""
        ui.input("Words", value=item.text, placeholder="e.g. {user} just followed!",
                 on_change=lambda e: self._change_item(index, text=e.value or "")) \
            .props(FIELD + " debounce=300").classes("w-full")
        FontPicker.build(item.font, lambda value: self._change_item(index, font=value),
                         empty="As the text defaults").props(FIELD).classes("w-full")
        with ui.row().classes("no-wrap gap-2 w-full"):
            ui.number("Size", value=item.size or None, min=0, max=300, step=2, placeholder="as the defaults",
                      on_change=lambda e: self._change_item(index, size=_number(e.value, 0))) \
                .props(FIELD).classes("flex-1").tooltip("Pixels, on a 1080 high canvas")
            ui.color_input("Colour", value=item.color,
                           on_change=lambda e: self._change_item(index, color=e.value or "")) \
                .props(FIELD + " clearable").classes("flex-1")
        with ui.row().classes("no-wrap gap-2 w-full"):
            ui.number("Outline", value=item.outline_width or None, min=0, max=20, step=1, placeholder="none",
                      on_change=lambda e: self._change_item(index, outline_width=_number(e.value, 0))) \
                .props(FIELD).classes("flex-1").tooltip("Pixels around the letters (instead of the soft shadow). "
                                                        "Empty = no outline")
            ui.color_input("Outline colour", value=item.outline_color,
                           on_change=lambda e: self._change_item(index, outline_color=e.value or "")) \
                .props(FIELD + " clearable").classes("flex-1").tooltip("Empty = black")
            ui.number("Most lines", value=item.lines or None, min=0, max=50, step=1, placeholder="no limit",
                      on_change=lambda e: self._change_item(index, lines=int(_number(e.value, 0)))) \
                .props(FIELD).classes("flex-1") \
                .tooltip("After that many lines the rest is cut with …, so a long name or message can't grow "
                         "without end. Empty = as many as it needs")
        if item.free:
            with ui.row().classes("no-wrap gap-2 w-full"):
                self._align(index, item)
                ui.number("Width %", value=item.width or None, min=0, max=100, step=5, placeholder="as needed",
                          on_change=lambda e: self._change_item(index, width=_number(e.value, 0))) \
                    .props(FIELD).classes("flex-1") \
                    .tooltip("How much of the screen's width it may use before its words wrap")

    def _file_item(self, index: int, item: AlertItem) -> None:
        """A picture, video or sound item: its file; a picture or video its height, a video or sound its volume."""
        empty = "the file its picture input gets" if item.kind != "sound" else "the file its sound input gets"
        self._file(f"{item.title} (empty = {empty})", item.file, FILE_TYPES[item.kind],
                   lambda value: self._change_item(index, redraw=True, file=value))
        with ui.row().classes("no-wrap gap-2 w-full"):
            if item.shows:
                ui.number("Height", value=item.size or None, min=0, max=1080, step=10, placeholder="its own",
                          on_change=lambda e: self._change_item(index, size=_number(e.value, 0))) \
                    .props(FIELD).classes("flex-1") \
                    .tooltip("Pixels, on a 1080 high canvas; its width follows. Empty = its own size (at most "
                             "45 % of the screen)")
            if item.kind != "picture":
                ui.number("Volume (0 to 1)", value=item.volume, min=0, max=1, step=0.1,
                          on_change=lambda e: self._change_item(index, volume=_number(e.value, 1))) \
                    .props(FIELD).classes("flex-1").tooltip("Times the alert's volume. 0 = no sound")
            if item.free:
                self._align(index, item)

    def _spot_fields(self, what: str, x: float, y: float, change) -> None:
        """X / Y to type or copy (his 12-27: "I want to make sure the positions are the same between sub and
        resub"), in percent of the screen or in pixels of the 1920 × 1080 canvas (his round 106: "a setting to
        show x/y in % and pixel value"). Kept in percent either way. change(x, y) gets both, in percent."""
        pixels = bool(app.storage.general.get(PIXELS_KEY, False))
        with ui.row().classes("no-wrap gap-2 w-full items-center"):
            for axis, value, whole in (("X", x, CANVAS[0]), ("Y", y, CANVAS[1])):
                def changed(e, axis=axis, whole=whole, value=value) -> None:
                    typed = _number(e.value, value * whole / 100 if pixels else value)
                    percent = round(typed * 100 / whole, 4) if pixels else typed
                    change(percent, y) if axis == "X" else change(x, percent)
                side = "width from the left" if axis == "X" else "height from the top"
                if pixels:
                    ui.number(f"{axis} px", value=round(value * whole / 100), min=-whole, max=2 * whole, step=1,
                              format="%.0f", on_change=changed) \
                        .props(FIELD + " debounce=400").classes("flex-1") \
                        .tooltip(f"{what}: pixels from the {'left' if axis == 'X' else 'top'} of the "
                                 f"{CANVAS[0]} × {CANVAS[1]} canvas")
                else:
                    ui.number(f"{axis} %", value=round(value, 2), min=-100, max=200, step=0.5, format="%.2f",
                              on_change=changed) \
                        .props(FIELD + " debounce=400").classes("flex-1") \
                        .tooltip(f"{what}: percent of the screen's {side}")
            ui.button("px" if not pixels else "%", on_click=self._flip_units) \
                .props("flat dense no-caps").tooltip("Show X / Y in pixels" if not pixels else "Show X / Y in percent")

    def _flip_units(self) -> None:
        app.storage.general[PIXELS_KEY] = not app.storage.general.get(PIXELS_KEY, False)
        self._options.refresh()

    def _align(self, index: int, item: AlertItem) -> None:
        ui.select(ALIGNS, value=item.align, label="It starts at its",
                  on_change=lambda e: self._change_item(index, align=e.value)) \
            .props(FIELD).classes("flex-1") \
            .tooltip("Left: the spot you drag it to is where it begins (good for a box to fill)")

    @ui.refreshable_method
    def _steps(self) -> None:
        """Its own animation (his round 104): a list of steps, each a spot, a size, how long it takes to get
        there and how long it then waits."""
        steps = self._rule.look.steps
        ui.label("Each step moves the whole alert to X / Y (pixels from where it sits; 0 / 0 = its own place) "
                 "and to its size in its seconds, then waits there. 0 seconds = it jumps there. E.g. X -2000 "
                 "in 0 seconds (off the screen on the left), then X 0 in 0.6 seconds: it slides in. How it goes "
                 "out stays as picked above.").classes("text-xs opacity-60")
        for index, step in enumerate(steps):
            with ui.row().classes("items-center no-wrap gap-1 w-full"):
                ui.label(f"{index + 1}.").classes("text-xs opacity-60 w-4 shrink-0")
                for name, label, lowest, highest, by in (("x", "X", -4000, 4000, 10), ("y", "Y", -4000, 4000, 10),
                                                         ("size", "Size %", 0, 1000, 10),
                                                         ("seconds", "Seconds", 0, 60, 0.1),
                                                         ("wait", "Wait", 0, 60, 0.5)):
                    ui.number(label, value=getattr(step, name), min=lowest, max=highest, step=by,
                              on_change=lambda e, i=index, n=name: self._change_step(i, **{n: _number(e.value, 0)})) \
                        .props(FIELD).classes("flex-1 min-w-0")
                ui.button(icon="delete", on_click=lambda i=index: self._drop_step(i)) \
                    .props("flat round dense").tooltip("Take this step away")
        with ui.row().classes("gap-2"):
            ui.button("Add a step", icon="add", on_click=self._add_step).props("no-caps outline dense")
            ui.button("Play", icon="play_arrow", on_click=lambda: self._send("play")).props("no-caps flat dense")

    def _fold_item(self, index: int) -> None:
        self._folded ^= {index}
        self._options.refresh()

    @ui.refreshable_method
    def _variations(self) -> None:
        """Bigger alerts from an amount on: per row the amount and its own text / picture / sound (empty = as
        the alert)."""
        variations = self._rule.variations
        ui.label("Bigger alerts from an amount" + (f" ({len(variations)})" if variations else "")) \
            .classes("text-sm font-semibold pt-1")
        ui.label("E.g. from 1000 bits another picture and sound. What you leave empty stays as the alert has it; "
                 "the highest amount that is reached wins.").classes("text-xs opacity-60")
        for index, variation in enumerate(variations):
            with ui.card().props("flat bordered").classes("w-full gap-2 p-2"):
                with ui.row().classes("items-center no-wrap gap-2 w-full"):
                    ui.number("From", value=variation.minimum, min=0, step=1,
                              on_change=lambda e, i=index: self._vary(i, minimum=int(_number(e.value, 0)))) \
                        .props(FIELD).classes("w-28 shrink-0")
                    ui.input("Text (empty = as the alert)", value=variation.text,
                             on_change=lambda e, i=index: self._vary(i, text=e.value or "")) \
                        .props(FIELD).classes("flex-1 min-w-0")
                    ui.button(icon="play_arrow", on_click=lambda v=variation: self._send("play", v.minimum)) \
                        .props("flat round dense").tooltip("Play it with this amount")
                    ui.button(icon="delete", on_click=lambda i=index: self._drop_variation(i)) \
                        .props("flat round dense").tooltip("Take this one away")
                self._file("Picture (empty = as the alert)", variation.image, PICTURE_TYPES,
                           lambda value, i=index: self._vary(i, image=value))
                self._file("Sound (empty = as the alert)", variation.sound, AUDIO_TYPES,
                           lambda value, i=index: self._vary(i, sound=value))
        ui.button("Add one", icon="add", on_click=self._add_variation).props("no-caps outline dense")

    @staticmethod
    def _file(label: str, value: str, endings: tuple[str, ...], save: Callable[[str], None]) -> None:
        with ui.row().classes("items-center no-wrap gap-1 w-full"):
            box = ui.input(label, value=value, on_change=lambda e: save((e.value or "").strip())) \
                .props(FIELD + " clearable").classes("flex-1 min-w-0")

            async def pick() -> None:
                path = await FileDialog(endings).open(box.value or "")
                if path:
                    box.set_value(path)

            ui.button(icon="folder_open", on_click=pick).props("flat round dense").tooltip("Pick a file on this PC")

    # ---- changes ----

    def _rename(self, name: str) -> None:
        self._store.save(replace(self._rule, name=name.strip()))
        if self._heading is not None:
            self._heading.set_text(self._rule.title)
        self._on_change()

    def _change_input(self, index: int, redraw: bool = False, **values: Any) -> None:
        rule = self._rule
        inputs = tuple(replace(spec, **values) if i == index else spec for i, spec in enumerate(rule.inputs))
        if values.get("kind") not in (None, "number"):
            inputs = tuple(replace(spec, amount=False) if i == index else spec for i, spec in enumerate(inputs))
        self._save(rule.with_inputs(inputs), redraw=redraw or "kind" in values)

    def _pick_event(self, event: str) -> None:
        if event and event != self._rule.event:
            made = self._users.set_alert_event(self._id, event)
            if made:
                with self._client:
                    ui.notify(f"Flow made in the folder Events: {', '.join(made)}", type="positive")
            self._options.refresh()
            self._on_change()

    def _delete(self) -> None:
        with ui.dialog() as sure, ui.card().classes("gap-3"):
            ui.label(f"Delete the alert {self._rule.title!r}?").classes("text-lg font-semibold")
            ui.label("Flows that play it keep its box, which then says it isn't there any more.") \
                .classes("text-sm opacity-80")

            def yes() -> None:
                sure.close()
                self._store.delete(self._id)
                self._on_delete()
                ui.navigate.to("/overlays?show=alerts")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Keep it", on_click=sure.close).props("no-caps flat")
                ui.button("Delete", icon="delete", on_click=yes).props("no-caps unelevated color=negative")
        sure.open()

    def _save(self, rule: AlertRule, redraw: bool = False, play: bool = False) -> None:
        self._store.save(rule)
        self._on_change()
        self._send("play" if play else "hold")
        if redraw:
            self._options.refresh()

    def _change_rule(self, **values: Any) -> None:
        self._save(replace(self._rule, **values), redraw="image" in values)

    def _change_look(self, play: bool = False, **values: Any) -> None:
        self._save(replace(self._rule, look=replace(self._rule.look, **values).checked()), play=play)

    def _change_item(self, index: int, redraw: bool = False, **values: Any) -> None:
        self._save(self._rule.with_item(index, replace(self._rule.items[index], **values)), redraw=redraw)

    def _set_free(self, index: int, on: bool) -> None:
        """On: an item that was never dragged gets a spot of its own below the free ones already there, so they
        don't start on top of each other."""
        item = self._rule.items[index]
        if on and (item.x, item.y) == (50.0, 50.0):
            there = sum(1 for i in self._rule.items if i.free)
            self._change_item(index, redraw=True, free=True, y=min(10.0 + 12.0 * there, 85.0))
        else:
            self._change_item(index, redraw=True, free=on)

    def _add_item(self, kind: str) -> None:
        self._save(self._rule.add_item(AlertItem(kind)), redraw=True)

    def _drop_item(self, index: int) -> None:
        self._folded.clear()  # the places moved
        self._save(self._rule.without_item(index), redraw=True)

    def _move_item(self, index: int, to: int) -> None:
        rule = self._rule
        moved = rule.moved_item(index, to)
        if moved is rule:
            return
        order = list(range(len(rule.items)))
        order.insert(to, order.pop(index))  # order[new place] = old place
        self._folded = {new for new, old in enumerate(order) if old in self._folded}
        self._save(moved, redraw=True)

    def _start_drag(self, index: int) -> None:
        self._dragging = index

    def _drop_on(self, index: int) -> None:
        dragged, self._dragging = self._dragging, None
        if dragged is not None:
            self._move_item(dragged, index)

    def _pick_animation(self, name: str) -> None:
        """A ready animation plays at once; "My own steps" shows its steps (with a first one to change)."""
        look = self._rule.look
        steps = look.steps or ((AnimationStep(x=-2000, seconds=0), AnimationStep(seconds=0.6))
                               if name == "custom" else ())
        self._save(replace(self._rule, look=replace(look, animation_in=name, steps=steps).checked()),
                   redraw=True, play=True)

    def _change_step(self, index: int, **values: Any) -> None:
        look = self._rule.look
        steps = tuple(AnimationStep.from_dict({**s.to_dict(), **values}) if i == index else s
                      for i, s in enumerate(look.steps))
        self._save(replace(self._rule, look=replace(look, steps=steps)))

    def _add_step(self) -> None:
        look = self._rule.look
        last = look.steps[-1] if look.steps else AnimationStep(seconds=0)
        self._save(replace(self._rule, look=replace(look, steps=(*look.steps, replace(last, wait=0)))), redraw=True)

    def _drop_step(self, index: int) -> None:
        look = self._rule.look
        self._save(replace(self._rule, look=replace(look, steps=look.steps[:index] + look.steps[index + 1:])),
                   redraw=True)

    def _moved(self, spot: dict[str, Any]) -> None:
        """A free item was dragged in the preview: where its anchor is now, in percent of the screen."""
        index, rule = spot.get("index"), self._rule
        if isinstance(index, int) and 0 <= index < len(rule.items):
            item = AlertItem.from_dict({**rule.items[index].to_dict(), "x": round(float(spot["x"]), 2),
                                        "y": round(float(spot["y"]), 2)})
            self._store.save(rule.with_item(index, item))
            self._on_change()
            self._options.refresh()  # its X / Y fields

    def _widened(self, size: dict[str, Any]) -> None:
        """A free text's side was dragged in the preview: how wide it may be, in percent of the screen."""
        index, rule = size.get("index"), self._rule
        if isinstance(index, int) and 0 <= index < len(rule.items):
            width = max(0.0, min(float(size["width"]), 100.0))
            self._store.save(rule.with_item(index, replace(rule.items[index], width=width)))
            self._on_change()
            self._options.refresh()  # its Width % field

    def _placed(self, spot: dict[str, Any]) -> None:
        """The list was dragged in the preview: its middle, in percent of the screen."""
        look = replace(self._rule.look, place="free", screen_x=round(float(spot["x"]), 2),
                       screen_y=round(float(spot["y"]), 2))
        self._store.save(replace(self._rule, look=look.checked()))
        self._on_change()
        self._options.refresh()

    def _list_spot(self, x: float, y: float) -> None:
        self._save(replace(self._rule, look=replace(self._rule.look, screen_x=x, screen_y=y).checked()), redraw=True)

    def _sized(self, size: dict[str, Any]) -> None:
        """A picture's or video's corner was dragged in the preview: its height, in canvas pixels."""
        index, rule = size.get("index"), self._rule
        if isinstance(index, int) and 0 <= index < len(rule.items):
            height = max(1.0, min(float(size["size"]), 1080.0))
            self._store.save(rule.with_item(index, replace(rule.items[index], size=height)))
            self._on_change()
            self._send("hold")  # the frame draws it again from what was saved
            self._options.refresh()

    def _center(self) -> None:
        self._save(replace(self._rule, look=replace(self._rule.look, place="free", screen_x=50.0, screen_y=50.0)
                           .checked()), redraw=True)

    def _reset(self) -> None:
        self._save(replace(self._rule, look=AlertLook(), items=tuple(i.plain() for i in self._rule.items)),
                   redraw=True)

    def _add_variation(self) -> None:
        rule = self._rule
        highest = max((v.minimum for v in rule.variations), default=0)
        self._store.save(replace(rule, variations=(*rule.variations, AlertVariation(max(highest * 2, 100)))))
        self._on_change()
        self._variations.refresh()

    def _drop_variation(self, index: int) -> None:
        rule = self._rule
        self._store.save(replace(rule, variations=tuple(v for i, v in enumerate(rule.variations) if i != index)))
        self._on_change()
        self._variations.refresh()

    def _vary(self, index: int, **values: Any) -> None:
        rule = self._rule
        self._store.save(replace(rule, variations=tuple(replace(v, **values) if i == index else v
                                                        for i, v in enumerate(rule.variations))))
        self._on_change()

    def _send(self, kind: str, amount: int | None = None) -> None:
        """hold: the alert stands in the frame; play: once, with its animation, then the standing one is back.
        amount: as if that many came (a bigger alert's own picture and words). Goes through the page the
        window was opened on, not through ui.run_javascript: that asks the element that was clicked for its
        page, and after a redraw of the settings that element is gone (the preview then never got the change)."""
        rule = self._rule
        if rule is None:  # deleted
            return
        example = rule.examples()
        if amount is not None and rule.has_amount:
            example[rule.amount_input] = amount

        try:
            payload = self._queue.payload(rule.alert_for(example))
        except FileNotFoundError as e:
            with self._client:
                ui.notify(str(e), type="warning", multi_line=True)
            return
        message = json.dumps({"type": kind, "alert": payload})
        self._client.run_javascript(f'document.getElementById("{self._frame}")?.contentWindow.postMessage({message}, "*")')


def _short(item: AlertItem) -> str:
    """What the item says or which file it is, for its head."""
    if item.kind == "text":
        return item.text
    return PureWindowsPath(item.file).name if item.file else "from its input"


def _number(value: Any, fallback: float) -> float:
    return float(value) if isinstance(value, (int, float)) else fallback
