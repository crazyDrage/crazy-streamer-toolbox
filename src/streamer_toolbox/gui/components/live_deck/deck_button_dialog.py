from collections.abc import Callable
from dataclasses import replace
from urllib.parse import quote

from nicegui import ui

from streamer_toolbox.core.actions.action_description import required_and_optional_params
from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.deck.deck_button import AGAIN, COLORS, GO_TO_PAGE, PAGE_ICON, TEXT_COLOR, DeckButton
from streamer_toolbox.core.deck.deck_images import KINDS, DeckImages
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.gui.components.file_dialog import FileDialog
from streamer_toolbox.gui.components.flow_editor.action_picker import ActionPicker
from streamer_toolbox.gui.components.time_of_day_button import TimeOfDayButton

ICONS = ("play_arrow", "stop", "bolt", "star", "favorite", "celebration", "music_note", "volume_up", "videocam",
         "movie", "photo_camera", "mic", "face", "pets", "emoji_nature", "local_fire_department", "water_drop",
         "timer", "loop", "swap_horiz", "open_with", "zoom_in", "visibility", "chat", "campaign", "redeem",
         "sports_esports", "home", "desktop_windows", "vibration", "auto_awesome", "waving_hand", "arrow_back",
         "arrow_forward")
DELETE = "delete"  # what open() gives when the button was deleted


class DeckButtonDialog:
    """Edits one Live deck button: what it does (runs a box, picked in the same window as the flow editor's
    Add box, with fixed values for its fields; or shows another page of the deck, like his SAMMI buttons; his
    round 63), its label, colour, text colour, icon or picture, and page; whether a press asks first, what a
    press does while it is still busy (his 11-25), and (a
    flow's button) the output of its flow it follows with its look when on (his 11-18). open() gives (button,
    page name), DELETE, or None (cancelled)."""

    def __init__(self, button: DeckButton | None, page: str, pages: list[str], actions: ActionRegistry,
                 flows: FlowLibrary, images: DeckImages, picker: Callable[[], ActionPicker],
                 taken: frozenset[str] = frozenset()) -> None:
        self._button = replace(button, params=dict(button.params)) if button else DeckButton("", "")
        self._new = button is None
        self._page = page
        self._pages = pages
        self._actions = actions
        self._flows = flows
        self._images = images
        self._picker = picker
        self._taken = taken  # the other buttons' IDs

    async def open(self) -> tuple[DeckButton, str] | str | None:
        button = self._button
        with ui.dialog() as dialog, ui.card().classes("w-[560px] max-w-[96vw] gap-3"):
            ui.label("New button" if self._new else "Button").classes("text-lg font-semibold")
            self._what()
            self._label = ui.input("Label", value=button.label,
                             on_change=lambda e: setattr(button, "label", e.value)) \
                .props("outlined dense").classes("w-full")
            ui.input("Button ID", value=button.id, on_change=lambda e: setattr(button, "id", (e.value or "").strip())) \
                .props("outlined dense").classes("w-full") \
                .tooltip("Its flow's Start · Manual gives it as `id`; Set / Get button value find the button by "
                         "it. Empty: one is made when saved")
            self._fields()
            ui.switch("Ask before it runs (big buttons: end stream, raid)", value=button.confirm,
                      on_change=lambda e: setattr(button, "confirm", e.value))
            self._again()
            self._state()
            ui.label("Colour").classes("text-sm font-semibold")
            self._colors()
            ui.color_input("Text colour", value=button.text_color,
                           on_change=lambda e: setattr(button, "text_color", e.value or TEXT_COLOR)) \
                .props("dense outlined").classes("w-36")
            ui.label("Picture").classes("text-sm font-semibold")
            self._picture()
            ui.label("Icon (shown when there is no picture)").classes("text-sm font-semibold")
            self._icons()
            if len(self._pages) > 1:
                ui.select(self._pages, value=self._page, label="Page",
                          on_change=lambda e: setattr(self, "_page", e.value)) \
                    .props("outlined dense").classes("w-full")
            with ui.row().classes("w-full items-center gap-2 pt-2"):
                if not self._new:
                    ui.button("Delete", icon="delete", on_click=lambda: dialog.submit(DELETE)) \
                        .props("flat no-caps color=negative")
                ui.space()
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
                ui.button("Save", icon="check", on_click=lambda: self._save(dialog)).props("unelevated no-caps")
        result = await dialog
        if not dialog.is_deleted:
            dialog.delete()
        return result

    @ui.refreshable_method
    def _what(self) -> None:
        """What a press does: run a box or show another page."""
        going = self._button.action == GO_TO_PAGE
        ui.toggle({"box": "Runs a box", "page": "Goes to a page"}, value="page" if going else "box",
                  on_change=lambda e: self._set_kind(e.value)).props("no-caps dense unelevated")
        if going:
            ui.select(self._pages, value=self._button.params.get("page"), label="Page it shows",
                      on_change=lambda e: self._set(GO_TO_PAGE, {"page": e.value} if e.value else {})) \
                .props("outlined dense").classes("w-full")
            return
        action = self._button.action
        known = self._actions.get(action) if action in self._actions else None
        with ui.row().classes("w-full items-center no-wrap gap-2"):
            with ui.column().classes("flex-1 min-w-0 gap-0"):
                ui.label(f"{known.category_title} · {self._title(action)}" if known else
                         f"{action} isn't there anymore" if action else "Nothing yet") \
                    .classes("font-medium" if known else "opacity-60")
                if known and known.description:
                    ui.label(known.description).classes("text-xs opacity-60")
            ui.button("Change" if action else "Choose", icon="search", on_click=self._choose) \
                .props("outline dense no-caps").classes("px-2 shrink-0")

    async def _choose(self) -> None:
        name = await self._picker().pick("What the button runs")
        if name:
            self._set(name, {})

    def _set_kind(self, kind: str) -> None:
        if (kind == "page") == (self._button.action == GO_TO_PAGE):
            return
        if kind == "page" and self._button.icon == DeckButton("", "").icon:
            self._button.icon = PAGE_ICON
            self._icons.refresh()
        self._set(GO_TO_PAGE if kind == "page" else "", {})

    def _set(self, action: str, params: dict[str, str]) -> None:
        """What it does changed; a label that was the old one's name follows."""
        old_title = self._title(self._button.action)
        if action != self._button.action:
            self._button.state = ""  # another flow has other outputs
        self._button.action = action
        self._button.params = params
        if not self._button.label or self._button.label == old_title:
            self._label.set_value(self._title(action))
        self._what.refresh()
        self._fields.refresh()
        self._again.refresh()
        self._state.refresh()

    def _title(self, action: str) -> str:
        if action == GO_TO_PAGE:
            return self._button.params.get("page", "")
        if not action or action not in self._actions:
            return ""
        flow = self._flows.get(action[5:]) if action.startswith("flow.") else None
        return flow.label if flow else self._actions.get(action).title

    @ui.refreshable_method
    def _fields(self) -> None:
        """The action's fields (a flow's inputs): a value here goes with every press; empty = its default, or the
        press asks for it if it has none."""
        action = self._button.action
        if not action or action not in self._actions:
            return
        params = required_and_optional_params(self._actions.get(action))
        if not params:
            return
        flow = self._flows.get(action[5:]) if action.startswith("flow.") else None
        about = {i.name: i for i in flow.inputs} if flow else {}
        ui.label("Values it sends").classes("text-sm font-semibold")
        for param in params:
            name = param["name"]
            known = about.get(name)
            hint = (known.description if known else "") or ""
            if known and known.default not in (None, ""):
                hint = f"{hint + ' · ' if hint else ''}empty = {known.default}"
            asks = param["required"] and not (known and known.default not in (None, ""))
            if asks:
                empty = "sent empty" if name in self._button.no_ask else "it asks when pressed"
                hint = f"{hint + ' · ' if hint else ''}empty = {empty}"
            files = self._actions.get(action).files.get(name)  # an input of kind sound / image / video
            with ui.row().classes("no-wrap items-center gap-1 w-full"):
                field = ui.input(name.replace("_", " ").capitalize(), value=str(self._button.params.get(name, "")),
                                 on_change=lambda e, n=name: self._set_param(n, e.value)) \
                    .props("outlined dense").classes("flex-1 min-w-0")
                if files is not None:
                    ui.button(icon="folder_open", on_click=lambda f=field, k=files: self._pick_file(f, k)) \
                        .props("flat round dense").tooltip("Pick a file on this PC")
                if name in self._actions.get(action).times:  # an input of kind Time (his 12-24)
                    TimeOfDayButton.add(field)
            if asks:  # his 11-28: per field, "don't ask" next to what an empty one does
                with ui.row().classes("items-center gap-2 -mt-3"):
                    ui.label(hint).classes("text-xs opacity-60")
                    ui.checkbox("don't ask", value=name in self._button.no_ask,
                                on_change=lambda e, n=name: self._no_ask(n, e.value)) \
                        .props("dense size=xs").classes("text-xs")
            elif hint:
                ui.label(hint).classes("text-xs opacity-60 -mt-2")

    @staticmethod
    async def _pick_file(field: ui.input, endings: tuple[str, ...]) -> None:
        path = await FileDialog(endings).open(field.value or "")
        if path:
            field.set_value(path)

    def _no_ask(self, name: str, on: bool) -> None:
        names = [n for n in self._button.no_ask if n != name]
        self._button.no_ask = names + [name] if on else names
        self._fields.refresh()  # the hint says what an empty field does

    @ui.refreshable_method
    def _again(self) -> None:
        """His 11-25: pressed again while busy: run side by side, skip until finished, or skip for some seconds
        (a scene switch: no double press). Not for a button that shows a page."""
        button = self._button
        if not button.action or button.action == GO_TO_PAGE:
            return
        with ui.row().classes("w-full items-center no-wrap gap-2"):
            choice = ui.select(AGAIN, value=button.again, label="Pressed again while busy") \
                .props("outlined dense").classes("flex-1")
            seconds = ui.number("Seconds", value=button.again_seconds, min=0.5, step=0.5, format="%g",
                                on_change=lambda e: setattr(button, "again_seconds", max(0.0, float(e.value or 0)))) \
                .props("outlined dense").classes("w-28")
            seconds.set_visibility(button.again == "seconds")

        def picked(value: str) -> None:
            button.again = value
            seconds.set_visibility(value == "seconds")

        choice.on_value_change(lambda e: picked(e.value))

    @ui.refreshable_method
    def _state(self) -> None:
        """His 11-18: an output of the button's flow sets its look (`"active": true` → the on look). Folds, open
        when it has one (rule 31)."""
        button, action = self._button, self._button.action
        if not action.startswith("flow.") or action not in self._actions:
            return
        outputs = list(self._actions.get(action).outputs)
        with ui.expansion("State: a look while on", icon="toggle_on", value=bool(button.state))                 .classes("w-full").props("dense"):
            if not outputs and not button.state:
                ui.label("This flow gives nothing back. Give it an End box or a Flow output box (e.g. active = "
                         "true), then pick that value here.").classes("text-xs opacity-70")
                return
            choices = {"": "No state", **{name: name for name in outputs}}
            if button.state and button.state not in choices:
                choices[button.state] = f"{button.state} (not in the flow anymore)"
            ui.select(choices, value=button.state, label="Follows this output of the flow",
                      on_change=lambda e: setattr(button, "state", e.value or ""))                 .props("outlined dense").classes("w-full")
            ui.label("On while its newest value is true, a number other than 0, or a text other than false / off / "
                     "no. Every run of the flow counts, also one something else started. Empty fields below: the "
                     "normal look; a small light shows it is on.").classes("text-xs opacity-60")
            ui.input("Label when on", value=button.on_label,
                     on_change=lambda e: setattr(button, "on_label", e.value))                 .props("outlined dense").classes("w-full")
            with ui.row().classes("w-full gap-2"):
                ui.color_input("Colour when on", value=button.on_color,
                               on_change=lambda e: setattr(button, "on_color", e.value or ""))                     .props("dense outlined clearable").classes("w-40")
                ui.color_input("Text colour when on", value=button.on_text_color,
                               on_change=lambda e: setattr(button, "on_text_color", e.value or ""))                     .props("dense outlined clearable").classes("w-40")
            ui.input("Icon when on (a Material icon name)", value=button.on_icon,
                     on_change=lambda e: setattr(button, "on_icon", e.value.strip()))                 .props("outlined dense").classes("w-full")

    def _set_param(self, name: str, value: str) -> None:
        if value.strip():
            self._button.params[name] = value
        else:
            self._button.params.pop(name, None)

    @ui.refreshable_method
    def _colors(self) -> None:
        with ui.row().classes("gap-2 items-center"):
            for color in COLORS:
                chosen = color == self._button.color
                ui.button(on_click=lambda c=color: self._set_color(c)) \
                    .props(f"round dense unelevated {'icon=check' if chosen else ''}") \
                    .style(f"background:{color} !important; color:white; width:32px; height:32px")
            ui.color_input(value=self._button.color, on_change=lambda e: self._set_color(e.value, refresh=False)) \
                .props("dense outlined").classes("w-36")

    def _set_color(self, color: str, refresh: bool = True) -> None:
        if color:
            self._button.color = color
        if refresh:
            self._colors.refresh()

    @ui.refreshable_method
    def _picture(self) -> None:
        """The button's picture: one shown with Remove and the fill switch, or a field to add one."""
        button = self._button
        if button.image:
            with ui.row().classes("items-center gap-3 w-full"):
                ui.element("div").classes("w-16 h-16 rounded").style(
                    f"background:{button.color} url('{DeckImages.url(quote(button.image))}') center / "
                    f"{'cover' if button.fill else 'contain'} no-repeat")
                with ui.column().classes("gap-1"):
                    ui.label(button.image).classes("text-xs font-mono break-all")
                    ui.switch("Fill the button (the edges may be cut)", value=button.fill,
                              on_change=lambda e: self._set_fill(e.value))
                ui.space()
                ui.button("Remove", icon="close", on_click=self._remove_picture).props("flat dense no-caps")
            return

        async def uploaded(e) -> None:
            try:
                self._button.image = self._images.add(e.file.name, await e.file.read())
            except Exception as error:
                ui.notify(f"Not added: {error}", type="negative", multi_line=True)
                return
            self._picture.refresh()

        ui.upload(on_upload=uploaded, auto_upload=True, max_files=1) \
            .props(f'accept="{",".join(KINDS)}" flat bordered dense '
                   'label="Press + to pick a picture, or drop it here"').classes("w-full")

    def _set_fill(self, fill: bool) -> None:
        self._button.fill = fill
        self._picture.refresh()

    def _remove_picture(self) -> None:
        self._button.image = ""  # the file stays in the folder: another button may show it
        self._picture.refresh()

    @ui.refreshable_method
    def _icons(self) -> None:
        with ui.element("div").classes("grid grid-cols-8 gap-1 w-full"):
            # the first choice is no icon: only the label (his 12-10)
            ui.button(icon="block", on_click=lambda: self._set_icon("")) \
                .props(f"dense {'unelevated' if not self._button.icon else 'flat'}").tooltip("No icon, only the text")
            for name in ICONS:
                chosen = name == self._button.icon
                ui.button(icon=name, on_click=lambda n=name: self._set_icon(n)) \
                    .props(f"dense {'unelevated' if chosen else 'flat'}").tooltip(name)
        ui.input("or any Material icon name (empty: no icon)", value=self._button.icon,
                 on_change=lambda e: setattr(self._button, "icon", e.value.strip())) \
            .props("outlined dense").classes("w-full")

    def _set_icon(self, name: str) -> None:
        self._button.icon = name
        self._icons.refresh()

    def _save(self, dialog: ui.dialog) -> None:
        if not self._button.action:
            ui.notify("Pick what the button runs", type="warning")
            return
        if self._button.action == GO_TO_PAGE and not self._button.params.get("page"):
            ui.notify("Pick the page it shows", type="warning")
            return
        if self._button.id in self._taken:
            ui.notify(f"Another button has the ID {self._button.id}: pick another one", type="warning")
            return
        if not self._button.label.strip():
            self._button.label = self._title(self._button.action) or self._button.action
        dialog.submit((self._button, self._page))
