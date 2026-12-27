from collections.abc import Callable
from dataclasses import replace

from nicegui import app, ui

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.actions.box_filter_store import BoxFilterStore
from streamer_toolbox.gui.components.sure_to_delete import sure_to_delete
from streamer_toolbox.gui.components.file_dialog import FileDialog
from streamer_toolbox.gui.components.flow_editor.action_picker import SwitchedOff
from streamer_toolbox.gui.components.flow_editor.gone_fields import remove_gone_fields
from streamer_toolbox.gui.components.flow_editor.practice_guide import PracticeGuide
from streamer_toolbox.gui.components.flow_editor.practice_recorder import PracticeRecorder
from streamer_toolbox.gui.components.flow_editor.practice_step_editor import PracticeStepEditor
from streamer_toolbox.core.learn.flow_rebuild import FlowRebuild
from streamer_toolbox.core.learn.practice_state import PracticeState
from streamer_toolbox.core.learn.practice_book import PracticeBook
from streamer_toolbox.core.actions.registered_action import OptionsProvider
from streamer_toolbox.core.data.box_value import understand
from streamer_toolbox.core.events.last_events import LastEvents
from streamer_toolbox.core.files.box_value_files import BoxValueFiles
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_input import FlowInput
from streamer_toolbox.core.flows.flow_runner import KINDS
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.events.event_fields import EVENT_FIELDS
from streamer_toolbox.core.flows.chat_match import MODES, mode_of, to_match
from streamer_toolbox.core.flows.number_match import COMPARE, CROSSING, compare_of, to_compare
from streamer_toolbox.core.flows.role_match import ROLE_KEYS, roles_match, roles_of
from streamer_toolbox.gui.components.keep_typed import keep_typed
from streamer_toolbox.gui.components.account_picker import AccountPicker
from streamer_toolbox.gui.components.role_picker import RolePicker
from streamer_toolbox.core.flows.flow_gate import WHEN_BUSY
from streamer_toolbox.core.flows.flow_trigger import ACCOUNTS, ALL, MAIN, SHARED, FlowTrigger
from streamer_toolbox.core.flows.flow_wire import INPUT, START
from streamer_toolbox.core.testing.test_item import TRIGGER
from streamer_toolbox.core.testing.test_view import TestView
from streamer_toolbox.core.variables.variable_store import VariableStore
from streamer_toolbox.gui.components.flow_uses_window import FlowUsesWindow
from streamer_toolbox.gui.components.folder_field import FolderField
from streamer_toolbox.gui.components.flow_editor.flow_box_view import FlowBoxView
from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft
from streamer_toolbox.gui.components.flow_editor.flow_list_view import FlowListView
from streamer_toolbox.gui.components.flow_editor.key_dialog import KeyDialog
from streamer_toolbox.gui.components.flow_editor.node_editor import NodeEditor
from streamer_toolbox.gui.components.flow_editor.start_examples import StartExamples
from streamer_toolbox.gui.components.flow_editor.common_event_sources import CommonEventSources
from streamer_toolbox.gui.components.flow_editor.trigger_kinds import (NUMBER_TRIGGERS, TRIGGER_CHOICES, TRIGGER_INFO,
                                                                       TRIGGER_SELECTS,
                                                                       TRIGGER_KINDS, offered_triggers)
from streamer_toolbox.gui.components.flow_editor.trigger_picker import TriggerPicker
from streamer_toolbox.gui.components.time_of_day_button import TimeOfDayButton

VIEWS = {"list": "List", "boxes": "Boxes"}
KEY = "key.pressed"  # its key is picked in a window (KeyDialog)
KEPT_KEYS = (*ROLE_KEYS, ACCOUNTS, SHARED)  # filters a trigger keeps when its own field changes
SHARED_CHAT = ("twitch.chat", "chat")  # chat triggers that may hear a collab's shared chat
# a chat trigger's "Shared chat" choice → what its match saves under SHARED ("" = nothing saved: own chat only)
SHARED_CHOICES = {"": "Own chat only", "*": "Own + shared chat", "true": "Shared chat only"}


REDEEM = "twitch.redeem"  # its form has the refund checkbox
ANY = "*"  # a trigger's "any": its dropdown shows it as ALL


class FlowEditor:
    """One open flow editor (one per browser tab, so tabs don't share a draft): name, description, inputs,
    triggers, and the boxes as a list or as boxes with wires. In the box view each trigger is a Start box and the
    inputs are the Input box (his round 63): they are set in its panel; the list view has them on top."""

    def __init__(self, draft: FlowDraft, old_name: str | None, library: FlowLibrary, actions: ActionRegistry,
                 runner: FlowRunner, variables: VariableStore, box_files: BoxValueFiles,
                 trigger_choices: dict[str, OptionsProvider] | None = None,
                 box_filters: BoxFilterStore | None = None, switched_off: SwitchedOff | None = None,
                 last_events: LastEvents | None = None, test_view: TestView | None = None,
                 trigger_accounts: Callable[[str], list[str]] | None = None,
                 practices: PracticeBook | None = None, uses: FlowUsesWindow | None = None) -> None:
        self._uses = uses  # where this flow is used: the button next to its file name
        self._practices = practices  # the practice of this flow (when it is one), and the Practice button
        self._last_events = last_events
        # a trigger kind → the accounts whose events come in now (Twitch with several: the Account select)
        self._trigger_accounts = trigger_accounts or (lambda kind: [])
        self._test_view = test_view
        self._draft = draft
        self._old_name = old_name
        self._opened_with = (draft.folder, draft.hidden)
        self._library = library
        self._trigger_choices = trigger_choices or {}
        self._switched_off = switched_off
        self._view = app.storage.general.get("flow_view", "boxes")  # his round 63: boxes first
        self._runner = runner
        self._running = False  # a run of this flow goes on (the Stop button shows)
        self._ran: frozenset[str] = frozenset()  # the boxes of the last Test run without an error (practice)
        self._nodes = NodeEditor(actions, runner, variables, box_files, draft, self._changed, box_filters,
                                 switched_off, test_view)
        # a box that only gives values has no run wire, also in a flow saved before it was one (shoutout_clip)
        for node in draft.nodes:
            if self._nodes.dots.data_only(node):
                draft.take_off_run_wires(node.id)
        self._gone_fields = remove_gone_fields(draft, actions)
        self._list = FlowListView(draft, self._nodes)
        self._boxes = FlowBoxView(draft, self._nodes, self._test_run, self._test_from, self._start_form,
                                  self._add_trigger)

    def build(self) -> None:
        FlowBoxView.add_head()
        draft = self._draft
        if self._gone_fields:
            ui.notify("Took off fields the called flow doesn't have any more: " + "; ".join(self._gone_fields) +
                      ". Save to keep it that way.", type="info", multi_line=True, timeout=15000)
        with ui.row().classes("items-center gap-2 w-full"):
            ui.button(icon="arrow_back").props("flat round href=/flows").tooltip("Back to Flows (unsaved changes "
                                                                                 "are lost)")
            ui.input("Name", value=draft.label, on_change=lambda e: setattr(draft, "label", e.value)) \
                .classes("text-lg flex-1 min-w-[12rem]")
            ui.toggle(VIEWS, value=self._view, on_change=lambda e: self._switch(e.value)).props("no-caps")
            ui.button("Test run", icon="play_circle", on_click=self._test_run).props("no-caps outline") \
                .tooltip("Runs the flow as it is now (not saved yet is fine) and shows on each box what it gave")
            stop = ui.button("Stop", icon="stop", on_click=self._stop).props("no-caps unelevated color=negative") \
                .tooltip("Stops this flow where it is: its Test runs and its real runs (a loop too)")
            stop.bind_visibility_from(self, "_running")
            ui.timer(1.0, lambda: setattr(self, "_running", self._runner.running(self._draft.name) > 0))
            ui.button("Save", icon="save", on_click=self._save).props("no-caps unelevated")
            ui.button("Save as template", icon="bookmark_add", on_click=self._save_template).props("no-caps outline")
            saved = self._library.get(self._old_name) if self._old_name else None
            if self._practices is not None and saved is not None and self._practices.can_practice(saved):
                self._practice_menu(saved)
            if self._old_name:  # a saved flow (his 11-14: "there is no delete button")
                ui.button(icon="delete", on_click=self._delete).props("flat round color=negative") \
                    .tooltip("Delete this flow")
        with ui.row().classes("items-center gap-4 w-full"):
            ui.label(f"File: {self._library.folder / (draft.name + '.toml')}" if draft.name
                     else "New flow: the file name comes from the name when you save.").classes("text-xs opacity-60")
            if self._uses is not None and self._old_name and self._library.get(self._old_name) is not None:
                self._used_button(self._old_name)
        with ui.row().classes("items-start no-wrap gap-4 w-full"):
            ui.textarea("What it does", value=draft.description,
                        on_change=lambda e: setattr(draft, "description", e.value)) \
                .props("autogrow").classes("flex-1 min-w-0")
            FolderField(self._library.folders(), draft.folder,
                        on_change=lambda folder: setattr(draft, "folder", folder)).build() \
                .classes("w-56").tooltip("Where the Flows page lists it: pick one or type a new name")
        with ui.row().classes("items-center gap-4 w-full"):
            ui.switch("Flow on", value=draft.enabled, on_change=lambda e: setattr(draft, "enabled", e.value)) \
                .tooltip("Off: the flow doesn't start at all: not by its button, SAMMI, the API, another flow or "
                         "a trigger. Test run here still works. Saved with the flow")
            ui.switch("Triggers on", value=draft.triggers_enabled,
                      on_change=lambda e: setattr(draft, "triggers_enabled", e.value)) \
                .tooltip("Off: its triggers don't start it; its button and everything else still do. Saved "
                         "with the flow")
            ui.switch("Offered as a box", value=draft.as_box, on_change=lambda e: setattr(draft, "as_box", e.value)) \
                .tooltip("Off: Add box in other flows doesn't list it. Flows that use it already keep their box. "
                         "Saved with the flow")
            ui.switch("Hidden in the list", value=draft.hidden, on_change=lambda e: setattr(draft, "hidden", e.value)) \
                .tooltip("On: the Flows page and its side list leave it out until you press Show hidden. It "
                         "still runs as before. Saved with the flow")
        with ui.row().classes("items-center gap-4 w-full"):
            ui.select(WHEN_BUSY, value=draft.when_busy, label="Started again while it still runs",
                      on_change=lambda e: setattr(draft, "when_busy", e.value)).classes("w-72") \
                .tooltip("Like SAMMI: Run alongside = overlappable (sounds), Wait in line = queueable (model "
                         "redeems, one after the other), Skip = neither (a second start does nothing)")
            ui.number("Cooldown (s)", value=draft.cooldown or None, min=0,
                      on_change=lambda e: setattr(draft, "cooldown", e.value or 0)).classes("w-32") \
                .tooltip("After a trigger started it, other triggers wait this long (its button doesn't)")
            ui.number("Per viewer (s)", value=draft.user_cooldown or None, min=0,
                      on_change=lambda e: setattr(draft, "user_cooldown", e.value or 0)).classes("w-32") \
                .tooltip("The same viewer has to wait this long before starting it again")
        book = self._practices if self._old_name == draft.name else None
        practice = book.get(draft.name) if book else None
        if practice is not None:
            self._nodes.shown = practice.boxes
            editor = PracticeStepEditor(book, draft.name) if book.plan(draft.name) is not None else None
            PracticeGuide(practice, self._practice_state, self._practice_again,
                          editor.open if editor else None).build()
            if editor and ui.context.client.request.query_params.get("steps") == "edit":
                ui.timer(0.3, editor.open, once=True)
        elif book and book.recording(draft.name) is not None:
            PracticeRecorder(book, draft.name, self._current_flow, self._saved_now).build()
        self._steps_area()

    def _used_button(self, name: str) -> None:
        """His 12-21: "a button (and info) to show where the flow is used". Counted again on a click."""
        def show() -> None:
            button.set_text(self._uses.summary(name))
            self._uses.open(name, self._draft.label)

        button = ui.button(self._uses.summary(name), icon="hub", on_click=show) \
            .props("no-caps outline dense size=sm").classes("px-2") \
            .tooltip("The flows, Live buttons and templates that use this flow. A click on one opens it in a new "
                     "window; this one stays as it is")

    def _practice_menu(self, saved: Flow) -> None:
        """The practice of this flow (his 11-29): try it, edit its steps, or record one while building."""
        book = self._practices
        recording = book.recording(saved.name) is not None
        with ui.button(icon="sports_esports").props("flat round") \
                .tooltip("Practice: build this flow yourself, step by step (this flow stays as it is)"):
            with ui.menu():
                if (saved.nodes or saved.triggers) and not recording:
                    ui.menu_item("Try the practice", lambda: self._practice(saved))
                    ui.menu_item("Edit its steps", lambda: self._practice(saved, edit=True))
                if not recording:
                    ui.menu_item("Record a practice…", lambda: self._record(saved))

    def _practice(self, flow: Flow, edit: bool = False) -> None:
        """The flow's practice: made if it isn't there yet (the saved flow, not what is unsaved here), opened."""
        name = self._practices.start(flow)
        ui.navigate.to(f"/flows/edit?flow={name}" + ("&steps=edit" if edit else ""))

    async def _record(self, flow: Flow) -> None:
        """His 11-29: "edit the flow, save the step, add more parts, save the step". It begins from the flow as
        it is now in the editor."""
        has = self._practices.plan(FlowRebuild.name_for(flow.name)) is not None
        with ui.dialog() as dialog, ui.card().classes("w-[460px] max-w-[95vw]"):
            ui.label("Record a practice of this flow").classes("text-lg font-semibold")
            ui.markdown("What the flow has **now** is where the learner starts (delete boxes first to have them "
                        "built). Then change the flow and press **Save as step** after each step: what you added "
                        "becomes that step's checklist." +
                        ("\n\n**This flow has a practice already: recording replaces its steps.**" if has else "")) \
                .classes("text-sm")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("flat no-caps")
                ui.button("Start recording", icon="fiber_manual_record",
                          on_click=lambda: dialog.submit(True)).props("unelevated no-caps color=negative")
        if await dialog:
            self._practices.start_recording(await self._current_flow())
            ui.navigate.to(f"/flows/edit?flow={flow.name}")

    async def _saved_now(self) -> bool:
        """Save, as the Save button does; whether the flow in the editor is saved now (a problem stops it)."""
        await self._save()
        return self._library.get(self._draft.name) == self._draft.to_flow()

    async def _current_flow(self) -> Flow:
        """The flow as it is now in the editor (the canvas read back), saved or not."""
        if self._view == "boxes":
            await self._boxes.sync()
        return self._draft.to_flow()

    async def _practice_again(self) -> None:
        if await sure_to_delete("Start this practice over?", "The practice flow is made empty again: what you "
                                "built in it goes."):
            self._practices.again(self._draft.name)
            ui.navigate.to(f"/flows/edit?flow={self._draft.name}")

    async def _practice_state(self) -> PracticeState:
        """The flow as it is now (the canvas read back), for the practice's steps."""
        if self._view == "boxes":
            await self._boxes.sync()
        return PracticeState(self._draft.to_flow(), self._ran, self._library.get(self._draft.name))

    @ui.refreshable_method
    def _steps_area(self) -> None:
        if self._view == "boxes":
            self._boxes.build()
            return
        draft = self._draft
        with ui.row().classes("w-full gap-4 items-start"):
            with ui.expansion(f"Inputs ({len(draft.inputs)})", icon="input").classes("flex-1 min-w-[18rem]") as box:
                self._inputs(box)
            with ui.expansion(f"Triggers ({len(draft.triggers)})", icon="bolt").classes("flex-1 min-w-[18rem]") \
                    as box:
                self._triggers(box)
        self._list.build()

    def _changed(self, rebuild: bool = False, edit: Callable[[], None] | None = None) -> None:
        """edit: a change to the graph that renames outputs (taking a Switch case away); the box view makes it
        once it has read back the canvas, which still knows the old names."""
        if self._view == "boxes":
            self._boxes.changed(rebuild, edit)
            return
        if edit is not None:
            edit()
        if rebuild:
            self._list.build.refresh()

    async def _switch(self, view: str) -> None:
        if self._view == "boxes":
            await self._boxes.sync()
        self._view = view
        app.storage.general["flow_view"] = view
        self._steps_area.refresh()

    # ---- inputs and triggers ----

    def _start_form(self, box: str) -> None:
        """What is set on a Start box or the Input box, in its panel on the canvas."""
        if box == INPUT:
            self._inputs(None)
        elif self._draft.trigger(box) is not None:
            self._trigger_form(box)

    def _inputs(self, box: ui.expansion | None) -> None:
        """The inputs: on top of the list view (box = its expansion) or in the Input box's panel."""
        ui.label("Values the flow asks for when it runs, e.g. the video for a soundboard redeem. Each one is an "
                 "orange dot on the Input box (or ${input.name}). Without a default, the Live page asks for it and "
                 "SAMMI must send it.") \
            .classes("text-xs opacity-70")

        @ui.refreshable
        def rows() -> None:
            if box is not None:
                box.props(f'label="Inputs ({len(self._draft.inputs)})"')
            for index, item in enumerate(self._draft.inputs):
                # his 12-12: the default on a line of its own (next to name and kind it had no room)
                with ui.column().classes("gap-0 w-full pb-2"):
                    with ui.row().classes("items-center no-wrap gap-2 w-full"):
                        ui.input("name", value=item.name,
                                 on_change=lambda e, i=index: self._set_input(i, name=e.value)) \
                            .props("dense").classes("flex-1 min-w-0") \
                            .on("blur", lambda i=index, drawn=[item.name]: self._input_renamed(i, drawn))
                        # his 12-12 soundboard: a kind gives the input's field a picker (a sound file on a Live
                        # button)
                        ui.select({k: KINDS.get(k).title for k in KINDS.names()}, value=item.kind or "text",
                                  label="kind", on_change=lambda e, i=index: (self._set_input(
                                      i, kind="" if e.value == "text" else e.value), rows.refresh())) \
                            .props("dense options-dense").classes("w-32") \
                            .tooltip("What the input holds: a sound, picture or video file gets a file picker on "
                                     "its Live button and on its box in other flows; Time a clock; Number and Yes / "
                                     "no their field")
                        ui.button(icon="delete", on_click=lambda i=index: self._changed(
                            edit=lambda: (self._draft.inputs.pop(i), rows.refresh()))) \
                            .props("flat round dense")
                    with ui.row().classes("items-center no-wrap gap-1 w-full"):
                        default = ui.input("default", value=item.default or "",
                                           on_change=lambda e, i=index: self._set_input(i, default=e.value or None)) \
                            .props("dense").classes("flex-1 min-w-0")
                        kind = KINDS.get(item.kind) if item.kind in KINDS else None
                        if kind is not None and kind.extra == "files":
                            ui.button(icon="folder_open", on_click=lambda f=default, k=kind.setting: self._pick_default(
                                f, k)).props("flat round dense").tooltip("Pick a file on this PC")
                        if kind is not None and kind.extra == "times":  # his 12-24
                            TimeOfDayButton.add(default)
            ui.button("Add input", icon="add", on_click=lambda: self._changed(edit=lambda: (
                self._draft.inputs.append(FlowInput(f"value{len(self._draft.inputs) + 1}")), rows.refresh()))) \
                .props("no-caps flat dense")

        rows()

    @staticmethod
    async def _pick_default(field: ui.input, endings: tuple[str, ...]) -> None:
        path = await FileDialog(endings).open(field.value or "")
        if path:
            field.set_value(path)

    def _input_renamed(self, index: int, drawn: list[str]) -> None:
        """The name field left: the fields wired to the input (or using ${input.old}) follow the new name. Done
        after the canvas is read back, which still knows the old dot names (like a Value box's line). drawn[0]:
        the name the canvas knows, kept per row so a second rename follows too."""
        old, new = drawn[0], self._draft.inputs[index].name if index < len(self._draft.inputs) else ""
        if new and new != old:
            drawn[0] = new
            self._changed(rebuild=True, edit=lambda: self._draft.rename_input(old, new))
        else:
            self._changed(rebuild=True)

    def _set_input(self, index: int, **changes) -> None:
        item = self._draft.inputs[index]
        self._draft.inputs[index] = FlowInput(changes.get("name", item.name).strip(),
                                              changes.get("default", item.default), item.description,
                                              changes.get("kind", item.kind))

    def _triggers(self, box: ui.expansion) -> None:
        """The triggers on top of the list view; the box view shows each as its Start box."""
        ui.label("Besides its button, the flow also starts when one of these happens. Each one is a Start box of "
                 "its own (Boxes view): its orange dots give what happened: a redeem gives user, reward, input (the "
                 "text the viewer typed); a chat message user, message, args (the text after the command). A chat "
                 "trigger matches a command (!cat, with or without text after it), a text anywhere in the message "
                 "(Contains: lizard), or a Pattern with * like SAMMI.") \
            .classes("text-xs opacity-70")

        @ui.refreshable
        def rows() -> None:
            box.props(f'label="Triggers ({len(self._draft.triggers)})"')
            for trigger in self._draft.triggers:
                with ui.column().classes("w-full gap-0 pb-2"):
                    self._trigger_form(trigger.id, lambda i=trigger.id: self._changed(
                        edit=lambda: (self._draft.remove_trigger(i), rows.refresh())))
            ui.button("Add trigger", icon="add", on_click=lambda: self._add_trigger(rows.refresh)) \
                .props("no-caps flat dense")

        rows()

    async def _add_trigger(self, then: Callable[[], None] = lambda: None) -> None:
        """The Add trigger window; the one picked gets its Start box, wired like the Manual Start."""
        kinds = offered_triggers(self._switched_off, self._test_view)
        hidden = len(offered_triggers(self._switched_off)) - len(kinds)
        note = (f"{hidden} triggers hidden: {self._test_view.why()}. Change it in Settings → What "
                "you see") if hidden else ""
        works = (lambda kind: self._test_view.works(f"{TRIGGER}:{kind}")) if self._test_view else None
        picked = await TriggerPicker(kinds, note, works).pick()
        if picked is None:
            return
        trigger = FlowTrigger(picked.kind, {**({picked.match: picked.example} if picked.match else {}),
                                            **_select_default(picked.kind)})
        self._changed(edit=lambda: (self._draft.add_trigger(trigger), then()))

    def _trigger_form(self, trigger_id: str, delete: Callable[[], None] | None = None) -> None:
        """One trigger: its name (with a delete button in the list view) and what it matches."""
        trigger = self._draft.trigger(trigger_id)
        icon, text, key, _ = TRIGGER_KINDS.get(trigger.kind, ("bolt", trigger.kind, None, ""))
        if key is None:  # a kind this copy doesn't know: show what its file says
            key = next(iter(trigger.match), "match")
        elif not key and set(trigger.match) - set(KEPT_KEYS):  # e.g. an older Stream offline's "type"
            self._set_trigger(trigger_id, match=self._who(trigger_id))
        # the name on its own line (a long one fits), what it matches below; that line may wrap
        with ui.row().classes("items-center no-wrap gap-2 w-full"):
            ui.icon(icon).classes("text-primary")
            name = ui.label(text).classes("flex-1 min-w-0 text-sm font-medium")
            if trigger.kind in TRIGGER_INFO:
                name.tooltip(TRIGGER_INFO[trigger.kind])
            CommonEventSources.button(trigger.kind, text)  # Any platform: which connections start it
            if delete is not None:
                ui.button(icon="delete", on_click=delete).props("flat round dense")
        with ui.row().classes("items-start gap-2 w-full" + (" pl-8" if delete is not None else "")):
            if trigger.kind.rpartition(".")[2] == "chat":  # every platform's chat, and the common one
                self._chat_match(trigger_id, trigger.match)
            elif trigger.kind in NUMBER_TRIGGERS:
                self._number_match(trigger_id, key, str(trigger.match.get(key, "*")))
            elif trigger.kind == KEY:
                self._key_match(trigger_id, str(trigger.match.get(key, "")))
            elif not key:  # nothing to pick on it (Stream offline)
                ui.label("Starts every time; it has nothing to filter by.").classes("text-xs opacity-60")
            else:
                self._trigger_value(trigger_id, trigger.kind, key, str(trigger.match.get(key, "")))
                if trigger.kind in TRIGGER_SELECTS:
                    self._second_select(trigger_id, trigger.kind)
                if "role" in EVENT_FIELDS.get(trigger.kind, ()):
                    self._who_select(trigger_id)
            self._account_select(trigger_id)
        if trigger.kind == REDEEM:  # with the reward it is about (his round 63; one setting for the flow)
            ui.checkbox("Refund the redeem if it fails", value=self._draft.refund_on_fail,
                        on_change=lambda e: setattr(self._draft, "refund_on_fail", e.value)) \
                .classes("text-sm" + (" pl-8" if delete is not None else "")) \
                .tooltip("Also when held back by a cooldown or Skip. Only for rewards the toolbox made "
                         "(Twitch's rule). Counts for every redeem trigger of this flow")

    def _trigger_value(self, trigger_id: str, kind: str, key: str, value: str) -> None:
        """The reward (or other match) of a trigger: a list from the service when it has one, typing works too.
        Without a list it is a plain text field, saved as it is typed (a list's typed value needs Enter)."""
        def changed(e) -> None:
            self._set_trigger(trigger_id, match={key: e.value or "", **self._who(trigger_id)})

        provider = self._trigger_choices.get(kind) or TRIGGER_CHOICES.get(kind)
        if provider is None:
            ui.input(label=key, value=value, on_change=changed).props("dense").classes("flex-1 min-w-[10rem]")
            return
        current = [value] if value else []
        pick = ui.select(current, value=value or None, label=key, new_value_mode="add-unique",
                         on_change=changed).props("dense").classes("flex-1 min-w-[10rem]")
        keep_typed(pick)

        async def load() -> None:
            try:
                choices = await provider()
            except Exception as e:  # not connected: typing still works
                pick.props(f'hint="list not available: {str(e).replace(chr(34), chr(39))}"')
                return
            if isinstance(choices, dict):  # id → name (rewards): the trigger keeps the id, a rename can't break it
                self._by_id(trigger_id, key, pick, choices)
                return
            options = sorted(set(choices) | set(current), key=str.casefold)
            if ANY in options:  # * shows as ALL, on top (his 11-21); the trigger keeps *
                options = {ANY: "ALL", **{option: option for option in options if option != ANY}}
            pick.set_options(options, value=pick.value)

        ui.timer(0.1, load, once=True)

    def _by_id(self, trigger_id: str, key: str, pick: ui.select, choices: dict[str, str]) -> None:
        """A list of names whose items stand for ids (rewards): picking one saves name + id (key_id); a typed name
        or pattern (Lizard*) saves only the name. A saved id shows its name as it is on Twitch now."""
        id_key = f"{key}_id"
        match = self._draft.trigger(trigger_id).match
        saved = str(match.get(id_key, ""))
        name = choices.get(saved, str(match.get(key, "")))
        ids = {title: reward_id for reward_id, title in choices.items()}
        pick.set_options(sorted(set(ids) | ({name} if name else set()), key=str.casefold), value=name or None)
        if saved and saved not in choices:
            pick.props(f'hint="this {key} isn\'t in the redeem list anymore (deleted?): pick it again"')
        elif saved and name != match.get(key):
            self._set_trigger(trigger_id, match={**match, key: name})  # renamed on Twitch: show and save it

        def picked(e) -> None:
            text = e.value or ""
            found = {key: text, id_key: ids[text]} if text in ids else {key: text}
            self._set_trigger(trigger_id, match={**found, **self._who(trigger_id)})

        pick.on_value_change(picked)

    def _number_match(self, trigger_id: str, key: str, saved: str) -> None:
        """A trigger on a number (Heart rate changed): any, or higher than / lower than / equal to / rises above /
        falls below a number."""
        how, number = compare_of(saved) or ("", 100.0)

        def changed() -> None:
            amount.set_visibility(bool(pick.value))
            self._set_trigger(trigger_id, match={key: to_compare(pick.value, amount.value), **self._who(trigger_id)})

        def hint() -> str:
            if pick.value in CROSSING:
                return "Starts once, when it crosses the number."
            return "Starts at every change that fits; give the flow a cooldown if that is too often."

        pick = ui.select(COMPARE, value=how, label=key, on_change=changed).props("dense").classes("w-36 shrink-0")
        amount = ui.number(value=number, on_change=changed).props("dense").classes("w-24 shrink-0")
        amount.set_visibility(bool(how))
        ui.label().bind_text_from(pick, "value", backward=lambda _: hint()) \
            .classes("text-xs opacity-60 self-center")

    def _key_match(self, trigger_id: str, value: str) -> None:
        """A Key trigger: the key's name, typed or picked in a window (KeyDialog)."""
        field = ui.input(label="key", value=value,
                         on_change=lambda e: self._set_trigger(trigger_id,
                                                               match={"key": (e.value or "").strip().lower()})) \
            .props("dense").classes("flex-1 min-w-[10rem]")

        async def choose() -> None:
            picked = await KeyDialog(field.value or "").pick()
            if picked:
                field.set_value(picked)

        ui.button("Choose key", icon="keyboard", on_click=choose).props("no-caps outline dense") \
            .tooltip("Tick Ctrl / Alt / Shift and pick the key from a list, or press it")

    def _who(self, trigger_id: str) -> dict[str, str]:
        """The trigger's role and account filters as they are saved (kept when its other field changes), and its
        second dropdown's value (TRIGGER_SELECTS)."""
        trigger = self._draft.trigger(trigger_id)
        kept = (*KEPT_KEYS, TRIGGER_SELECTS[trigger.kind][0]) if trigger.kind in TRIGGER_SELECTS else KEPT_KEYS
        return {k: v for k, v in trigger.match.items() if k in kept}

    def _second_select(self, trigger_id: str, kind: str) -> None:
        """A trigger's second dropdown (Status change: on connect / on disconnect / on change, his 11-21). What it
        matches shows as it is saved; nothing saved = "*" (rule 29: no hidden filter)."""
        key, choices, _ = TRIGGER_SELECTS[kind]

        def changed(e) -> None:
            match = self._draft.trigger(trigger_id).match
            self._set_trigger(trigger_id, match={**match, key: e.value or ANY})

        value = str(self._draft.trigger(trigger_id).match.get(key, ANY))
        ui.select({**choices, **({value: value} if value not in choices else {})}, value=value, label="when",
                  on_change=changed).props("dense").classes("w-40 shrink-0")

    def _account_select(self, trigger_id: str) -> None:
        """Which accounts may start it (his answer 120): only when more than one account listens, or when it
        names some already (rule 29: a filter never hides). "main account" follows the main one (his ask of
        2026-11-05)."""
        match = self._draft.trigger(trigger_id).match
        listening = self._trigger_accounts(self._draft.trigger(trigger_id).kind)
        picked = [n.strip() for n in str(match.get(ACCOUNTS, "")).split(",") if n.strip()]
        if len(listening) < 2 and not picked:
            return

        def changed(names: list[str]) -> None:
            now = {k: v for k, v in self._draft.trigger(trigger_id).match.items() if k != ACCOUNTS}
            self._set_trigger(trigger_id, match={**now, **({ACCOUNTS: ", ".join(names)} if names else {})})

        if "." not in self._draft.trigger(trigger_id).kind:  # any platform: main or all (his ask of 2026-11-05)
            ui.select({MAIN: "Main account", ALL: "All accounts"}, value=ALL if ALL in picked else MAIN,
                      label="Account", on_change=lambda e: changed([] if e.value == MAIN else [ALL])) \
                .props("dense").classes("min-w-[10rem]") \
                .tooltip('Whose events start it. A finer check goes in the flow: its "account" dot, e.g. with '
                         'List has')
            return
        AccountPicker([MAIN, *listening], picked, changed,
                      labels={MAIN: "main account (whichever is the main one then)"})

    def _who_select(self, trigger_id: str, chat: bool = False) -> None:
        """Who may start it: a checkbox per role (RolePicker), on a trigger that names a viewer. Only chat tells
        a role: the others go by what the toolbox knows of the viewer (Settings → Viewer roles)."""
        def changed(roles: list[str]) -> None:
            match = self._draft.trigger(trigger_id).match
            self._set_trigger(trigger_id, match={**{k: v for k, v in match.items() if k not in ROLE_KEYS},
                                                 **roles_match(roles)})

        RolePicker(roles_of(self._draft.trigger(trigger_id).match), changed,
                   "" if chat else "This trigger doesn't tell the role itself: it is the one the toolbox knows of "
                                   "the viewer (Settings → Viewer roles); unknown counts as a plain viewer.")

    def _chat_match(self, trigger_id: str, match: dict) -> None:
        """A chat trigger: a command (!cat), a text the message contains (lizard), or a pattern with *."""
        mode, text = mode_of(match)

        def changed() -> None:
            field.props(f'hint="{MODES[how.value][1]}"')
            self._set_trigger(trigger_id, match={**to_match(how.value, field.value or ""), **self._who(trigger_id)})

        how = ui.select({m: label for m, (label, _) in MODES.items()}, value=mode, on_change=changed) \
            .props("dense").classes("w-28 shrink-0")
        field = ui.input(value=text, on_change=changed).props(f'dense hint="{MODES[mode][1]}"') \
            .classes("flex-1 min-w-[10rem]")
        self._who_select(trigger_id, chat=True)
        if self._draft.trigger(trigger_id).kind in SHARED_CHAT:
            self._shared_select(trigger_id)

    def _shared_select(self, trigger_id: str) -> None:
        """Shared chat in a collab (his 12-01): the other channel's messages start it too, or only those. Saved as
        the match's "shared" key; none = own chat only."""
        def changed(e) -> None:
            now = {k: v for k, v in self._draft.trigger(trigger_id).match.items() if k != SHARED}
            self._set_trigger(trigger_id, match={**now, **({SHARED: e.value} if e.value else {})})

        value = str(self._draft.trigger(trigger_id).match.get(SHARED, ""))
        ui.select({**SHARED_CHOICES, **({value: value} if value not in SHARED_CHOICES else {})}, value=value,
                  label="Shared chat", on_change=changed).props("dense").classes("w-48 shrink-0")             .tooltip("In a Twitch shared chat (a collab), messages written in the other channel come too. Their "
                     "\"channel\" dot says where; \"shared\" is true for them")

    def _set_trigger(self, trigger_id: str, **changes) -> None:
        self._draft.set_trigger(trigger_id, **changes)
        if self._view == "boxes":
            self._boxes.start_changed(trigger_id)  # its line under the title (the reward, the command)

    # ---- test run ----

    async def _test_run(self, start: str | None = None) -> None:
        """Test run from a Start box (start: its id; None = choose in the window when there are triggers)."""
        if self._view == "boxes":
            await self._boxes.sync()
        problem = self._problem()
        if problem:
            ui.notify(problem, type="warning")
            return
        values = {i.name: i.default for i in self._draft.inputs}
        chosen = {"start": start or (self._draft.triggers[0].id if self._draft.triggers else START)}
        event: dict = {}
        with ui.dialog() as dialog, ui.card().classes("w-[460px] max-w-[95vw]"):
            ui.label("Test run: this runs the flow for real (OBS, SAMMI, sounds, ...).").classes("text-sm")
            if start is None and self._draft.triggers:
                ui.select({box: self._nodes.dots.start_text(box)[0] for box in self._nodes.dots.start_boxes()[:-1]},
                          value=chosen["start"], label="Start at",
                          on_change=lambda e: (chosen.__setitem__("start", e.value), given.refresh())) \
                    .props("dense outlined").classes("w-full")
            for item in self._draft.inputs:  # e.g. the video's path for Play video
                ui.input(item.name, value="" if item.default is None else str(item.default),
                         on_change=lambda e, n=item.name: values.__setitem__(n, e.value)) \
                    .props("dense outlined").classes("w-full")

            @ui.refreshable
            def given() -> None:
                event.clear()
                known, last = self._last_start(chosen["start"])
                trigger = self._draft.trigger(chosen["start"])
                event.update(StartExamples.values([trigger] if trigger else [], last if known else None))
                if not event:
                    return
                ui.label("What the trigger gives (its Start box's orange dots)").classes("text-sm font-semibold")
                ui.label(("From the last real start; change them to try other cases." if known else
                          "Examples: change them to what the real trigger would give.")).classes("text-xs opacity-60")
                with ui.element("div").classes("grid grid-cols-2 gap-2 w-full"):
                    for name, value in event.items():
                        ui.input(name, value="" if value is None else str(value),
                                 on_change=lambda e, n=name: event.__setitem__(n, e.value)) \
                            .props("dense outlined").classes("w-full")

            given()
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("flat no-caps")
                ui.button("Run it", icon="play_arrow", on_click=lambda: dialog.submit(True)) \
                    .props("unelevated no-caps")
        if not await dialog:
            return
        inputs = {name: _typed(value) for name, value in values.items() if value not in (None, "")}
        typed = {name: _typed(value) for name, value in event.items()}
        await self._show_test(*await self._runner.test_run(self._draft.to_flow(), inputs, typed, start=chosen["start"]))

    def _stop(self) -> None:
        stopped = self._runner.stop(self._draft.name)
        ui.notify(f"Stopped {stopped} run{'s' if stopped != 1 else ''}" if stopped else "Nothing was running",
                  type="positive" if stopped else "info")
        self._running = False

    def _last_start(self, start: str) -> tuple[bool, dict | None]:
        """What a Start box gave last time: its own last start, else what its trigger's event gave last."""
        known, last = self._runner.last_result(self._draft.name, start) if self._draft.name else (False, None)
        trigger = self._draft.trigger(start)
        if not known and trigger is not None and self._last_events is not None:
            last = self._last_events.get(trigger.kind)
            known = last is not None
        return (True, last) if known and isinstance(last, dict) else (False, None)

    async def _test_from(self, node_id: str) -> None:
        """Test run from one box on (the canvas's right click menu): it and what is wired after it run for real;
        the flow's inputs are their defaults, the first trigger's Start box gives what it gave last time."""
        await self._boxes.sync()
        problem = self._problem()
        if problem:
            ui.notify(problem, type="warning")
            return
        start = next((t.id for t in self._draft.triggers if self._last_start(t.id)[0]), START)
        event = self._last_start(start)[1] or {}
        await self._show_test(*await self._runner.test_run(self._draft.to_flow(), None, event, start_at=node_id,
                                                     start=start))

    async def _show_test(self, results: list[dict], error: Exception | None) -> None:
        failed = getattr(error, "node_id", None)
        self._ran = frozenset() if error else frozenset(r["box"] for r in results if not r.get("skipped"))
        if self._view == "boxes":
            await self._boxes.show_run(results, failed, str(getattr(error, "cause", error or "")))
        if error is None:
            ui.notify(f"Test run done: {len(results)} boxes ran", type="positive")
        else:
            ui.notify(f"Test run stopped: {error}", type="negative", multi_line=True)

    # ---- saving ----

    async def _save(self) -> None:
        if self._view == "boxes":
            await self._boxes.sync()
        draft = self._draft
        problem = self._problem()
        if problem:
            ui.notify(problem, type="warning")
            return
        if not draft.name:
            draft.name = self._library.free_name(draft.label)
        self._keep_outside_changes()
        try:
            self._library.save(draft.to_flow(), self._old_name)
        except Exception as e:
            ui.notify(f"Not saved: {e}", type="negative", multi_line=True)
            return
        ui.notify(f"{draft.label} saved · action flow.{draft.name}", type="positive")
        if self._old_name != draft.name:
            ui.navigate.to(f"/flows/edit?flow={draft.name}")

    def _keep_outside_changes(self) -> None:
        """Move to folder / Hide in the side list's menu changed this flow while it is open: saving doesn't undo
        that, unless he changed that field here too."""
        draft = self._draft
        saved = self._library.get(self._old_name) if self._old_name else None
        if saved is not None:
            if draft.folder == self._opened_with[0]:
                draft.folder = saved.folder
            if draft.hidden == self._opened_with[1]:
                draft.hidden = saved.hidden
        self._opened_with = (draft.folder, draft.hidden)

    async def _delete(self) -> None:
        flow = self._library.get(self._old_name)
        if flow is None:
            ui.notify("It isn't saved (any more)", type="info")
            return
        if await sure_to_delete(f"Delete the flow {flow.label}?",
                                f"Deletes {self._library.folder / (flow.name + '.toml')} and the action "
                                f"{flow.action_name}. SAMMI buttons that call it will fail.",
                                self._uses.left_behind([flow]) if self._uses else None):
            self._library.delete(flow.name)
            ui.notify(f"{flow.label} deleted")
            ui.navigate.to("/flows")

    async def _save_template(self) -> None:
        if self._view == "boxes":
            await self._boxes.sync()
        problem = self._problem()
        if problem:
            ui.notify(problem, type="warning")
            return
        flow = self._draft.to_flow()
        name = self._library.free_template_name(flow.label)
        self._library.save_template(replace(flow, name=name))
        ui.notify(f"Template {flow.label} saved. New flow → From template uses it.", type="positive")

    def _problem(self) -> str:
        names = [i.name for i in self._draft.inputs]
        if not self._draft.label.strip():
            return "Give the flow a name first"
        if any(not n.isidentifier() for n in names):
            return "Input names: letters, digits and _ only, not starting with a digit"
        if len(set(names)) != len(names):
            return "Two inputs have the same name"
        loop = self._draft.to_flow().data_loop()
        if loop:
            boxes = " → ".join(n[1:] if n[:1] == "n" and n[1:].isdigit() else n for n in loop)
            return f"Boxes {boxes} need each other's value (their orange wires go round): take one of them away"
        return ""


def _typed(value):
    """Test run inputs are typed as text: "3" → 3, "0.5" → 0.5, "true" → True, other text stays text."""
    return understand(value) if isinstance(value, str) else value


def _select_default(kind: str) -> dict[str, str]:
    """A new trigger's second dropdown value (TRIGGER_SELECTS), e.g. Status change: on connect."""
    if kind not in TRIGGER_SELECTS:
        return {}
    key, _, default = TRIGGER_SELECTS[kind]
    return {key: default}
