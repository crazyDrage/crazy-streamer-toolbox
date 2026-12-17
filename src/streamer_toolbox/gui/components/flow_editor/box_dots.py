import inspect
from collections.abc import Callable
from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.actions.numbered_fields import count_field
from streamer_toolbox.core.actions.output_names import names_in
from streamer_toolbox.core.actions.registered_action import RegisteredAction
from streamer_toolbox.core.data.box_value import kind_of, understand
from streamer_toolbox.core.data.kind_check import KindCheck
from streamer_toolbox.core.data.value_helpers import HELPER, HELPERS, helpers_for
from streamer_toolbox.core.events.event_fields import EVENT_FIELDS
from streamer_toolbox.core.flows.box_wire import SETTINGS, WIRE_IN, box_ref, box_source, field_of, is_wire_in
from streamer_toolbox.core.flows.flow_runner import KINDS, PLACEHOLDER, FlowRunner
from streamer_toolbox.core.flows.flow_trigger import ID_KEYS, FlowTrigger
from streamer_toolbox.core.flows.flow_wire import DONE, INPUT, START
from streamer_toolbox.core.flows.started_by import FROM, ID
from streamer_toolbox.core.testing.test_inventory import OWN_FLOWS
from streamer_toolbox.core.values.value_kinds import line_kinds
from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft
from streamer_toolbox.gui.components.flow_editor.node_draft import NodeDraft
from streamer_toolbox.gui.components.flow_editor.param_input import LIVE, field_label
from streamer_toolbox.gui.components.flow_editor.trigger_catalog import start_title
from streamer_toolbox.gui.components.flow_editor.trigger_kinds import TRIGGER_KINDS
from streamer_toolbox.gui.components.flow_editor.value_editors import EDITORS


class BoxDots:
    """What a box of the flow being edited takes and gives, without drawing anything: its action, run outputs
    and title, its fields, its data dots (orange: every field is a dot on the left, wired or not; the box's
    result, the keys it is known to have and a Value box's lines are dots on the right) with their kinds, the
    wires a field may take and the warnings for a wrong kind, and the one line that sums the box up. NodeEditor
    (the form) and the two views of the flow ask it."""

    def __init__(self, actions: ActionRegistry, runner: FlowRunner, draft: FlowDraft,
                 trigger_works: Callable[[str], bool] | None = None) -> None:
        self._trigger_works = trigger_works  # a trigger kind has a yes under Works (None: not known, no flask)
        self._actions = actions
        self._runner = runner
        self._draft = draft

    def action(self, name: str) -> RegisteredAction | None:
        return self._actions.get(name) if name in self._actions else None

    def untested(self, node: NodeDraft) -> bool:
        """A box without a yes under Works in the test record: the flask, like in the Add box window (his
        11-25). His own flows as boxes never have one."""
        action = self.action(node.action)
        return bool(action and not action.is_tested and action.category != OWN_FLOWS)

    def data_only(self, node: NodeDraft) -> bool:
        """A box that only gives values: no run dots, no run wire (Value, Get variable; a frozen box)."""
        action = self.action(node.action)
        return node.frozen is not None or bool(action and action.data_only)

    def ports(self, name: str, params: dict[str, Any] | None = None) -> tuple[str, ...]:
        action = self.action(name)
        return (action.ports_for(params or {}) if action else ()) or (DONE,)

    def title(self, name: str) -> str:
        action = self.action(name)
        return f"{action.category_title} · {action.title}" if action else name

    def entries(self, node: NodeDraft) -> list[str]:
        """The box's extra run dots on the left, after its normal one: a Loop's "stop", a run dot per line of a box
        with lines (Choose value's value_1, value_2, ...)."""
        action = self.action(node.action)
        return [*action.entries, *action.starts, *action.entry_lines(node.params)] if action else []

    def lines(self, name: str, params: dict[str, Any]) -> list[str]:
        """The run dots of a box with lines (Choose value, End), each starting it with its own value; else []."""
        action = self.action(name)
        return action.entry_lines(params) if action else []

    def starts(self, name: str, params: dict[str, Any]) -> list[str]:
        """The extra run dots that can start the box (its lines, a Loop's switch): FlowOutline follows them."""
        action = self.action(name)
        return action.starts_at(params) if action else []

    def lines_of(self, node: NodeDraft) -> list[str]:
        return self.lines(node.action, node.params)

    def data_inputs(self, node: NodeDraft) -> list[str]:
        """The orange dots on the left: every field of the box in the action's order, wired or not (his round 45:
        inputs are always shown). Left out while they have no wire: a field the chosen way doesn't use, the
        number of a Switch's cases, and a Value box's lines. A box with lines has a field per line (value_1, ...)
        in place of the one its action takes (value)."""
        if node.frozen is not None:  # frozen: no inputs, only what it saved
            return []
        wired = [k for k, v in node.params.items() if is_wire_in(v)]
        action = self.action(node.action)
        if action is None:
            return wired
        leave = {action.value_lines, count_field(action.port_fields) if action.port_fields else ""}
        names = [k for k in self._fields(action, node)
                 if k in wired or (k not in leave and action.shows(k, node.params))]
        return names + [k for k in wired if k not in names]

    @staticmethod
    def _fields(action: RegisteredAction, node: NodeDraft) -> list[str]:
        """The action's fields; a box with lines has its numbered ones in place of the one they stand for, and End
        its named values after its own."""
        names = list(box_parameters(action))
        if action.entry_fields in names:
            at = names.index(action.entry_fields)
            names[at:at + 1] = action.entry_lines(node.params)
        return names + action.lines_named(node.params)

    def data_outputs(self, node: NodeDraft) -> list[tuple[str, str]]:
        """(field, label) per orange dot on the right: a Value box's lines, else one "result" dot for a box whose
        action gives something back (field "" = the whole result), followed by a dot for each key the result
        is known to have (Video info's width, height, ...) and the box's own ones (own_outputs). The last one is
        `settings` when its "Give its settings" switch is on (his 12-08; drawn at the bottom of the box)."""
        dots = self._data_outputs(node)
        if node.gives_settings and node.frozen is None and self.action(node.action) is not None:
            dots.append((SETTINGS, "settings"))
        return dots

    def _data_outputs(self, node: NodeDraft) -> list[tuple[str, str]]:
        if node.frozen is not None:  # frozen: its saved answer, the keys with their values
            value = node.frozen.value
            if isinstance(value, dict):
                return [("", "result"), *((str(k), f"{k} = {_short(v)}") for k, v in value.items())]
            return [("", f"result = {_short(value)}")]
        action = self.action(node.action)
        if action is None:
            return []
        if action.value_lines:
            return [(name, f"{name} · {kind}" if kind else name) for name, kind in self._line_kinds(node).items()]
        if not (_gives_result(action) or action.outputs or node.outputs):
            return []
        return [("", "result"), *((name, f"{name} · {kind}" if kind else name)
                                  for name, kind in (action.outputs | self.own_outputs(node)).items())]

    def own_outputs(self, node: NodeDraft) -> dict[str, str]:
        """The data dots of this one box ({key: kind}) beyond the ones its kind always has: the keys of what is
        wired into its keys_of field (Object values: they follow the wire, and are kept on the box for when
        nothing is known), the names typed into its output_names field (Run Python), else the ones picked from its
        last result (Dots from this result)."""
        action = self.action(node.action)
        if action is None:
            return {}
        if action.output_names:
            names = names_in(node.params.get(action.output_names))
            node.outputs = {name: node.outputs.get(name, "") for name in names}
        if action.keys_of:
            found = self._keys_of(node.params.get(action.keys_of))
            if found is not None:
                node.outputs = found
        return {k: v for k, v in node.outputs.items() if k not in action.outputs}

    def known_keys(self, value: Any) -> dict[str, str] | None:
        """{key: kind} of the object a field holds or is wired to, as far as the editor knows it (else None)."""
        return self._keys_of(value)

    def _keys_of(self, value: Any) -> dict[str, str] | None:
        """{key: kind} of the object a field holds or is wired to (a Value line, a box's last result); None when
        that isn't known (nothing wired, never run)."""
        source = box_source(value)
        if source is None:
            known = understand(value) if isinstance(value, str) and value != WIRE_IN else value
        else:
            box, field = source
            other = self._draft.node(box)
            action = self.action(other.action) if other else None
            if action is not None and field == SETTINGS:
                return self._settings_keys(other, action)
            if action is not None and action.value_lines:
                lines = other.params.get(action.value_lines)
                line = lines.get(field) if isinstance(lines, dict) else None
                known = understand(line) if isinstance(line, str) else line
            else:
                ran, result = self.last_result(box)
                if not ran:
                    return None
                try:
                    known = field_of(result, field, "it")
                except KeyError:
                    return None
        return {str(k): kind_of(v) for k, v in known.items()} if isinstance(known, dict) else None

    def _settings_keys(self, node: NodeDraft, action: RegisteredAction) -> dict[str, str]:
        """{field: kind} of a box's `settings` dot: what it ran with last time, else its fields (kinds from what
        each takes), so Object values shows a dot per field before the flow ever ran."""
        ran, settings = self.last_result(node.id + SETTINGS)
        if ran and isinstance(settings, dict):
            return {str(k): kind_of(v) for k, v in settings.items()}
        return {name: KindCheck.of_annotation(p.annotation) for name, p in box_parameters(action).items()}

    def start_boxes(self) -> list[str]:
        """The boxes the flow has without adding them (his round 63): Manual Start, a Start per trigger, Input."""
        return [START, *(t.id for t in self._draft.triggers), INPUT]

    def start_outputs(self, node_id: str) -> list[tuple[str, str]]:
        """The orange dots of a Start box (what its trigger gives: user, message, ...) or of the Input box (the
        flow's inputs); Manual Start: what started it (his 12-09: from, and id: the Live button's ID)."""
        if node_id == INPUT:
            return [(i.name, i.name) for i in self._draft.inputs if i.name]
        if node_id == START:
            return [(FROM, FROM), (ID, ID)]
        trigger = self._trigger(node_id)
        return [(field, field) for field in EVENT_FIELDS.get(trigger.kind, ())] if trigger else []

    def start_text(self, node_id: str) -> tuple[str, str]:
        """A Start box's or the Input box's title and the line under it: "Start · Twitch · Redeem",
        "Hydrate!"."""
        if node_id == INPUT:
            return "Input", "what a button, the API or another flow gives"
        trigger = self._trigger(node_id)
        if trigger is None:
            return "Start · Manual", "button, SAMMI, Kit, API, another flow"
        _, name, key, _ = TRIGGER_KINDS.get(trigger.kind, ("", trigger.kind, None, ""))
        # the kind's own field (a command, a reward's name) by its value alone, every other filter with its name:
        # a sub's "gift: false" was not shown at all, so a gifted sub seemed to be let through (his round 82)
        own = str(trigger.match.get(key, "")).strip() if key else ""
        others = [f"{k}: {v}" for k, v in trigger.match.items() if k != key and k not in ID_KEYS and str(v).strip()]
        return start_title(trigger.kind, name), ", ".join(([own] if own else []) + others)

    def start_untested(self, node_id: str) -> bool:
        """A Start box whose trigger nobody has said works yet: the flask, like a box (his 11-25)."""
        trigger = self._trigger(node_id)
        return bool(trigger and self._trigger_works and not self._trigger_works(trigger.kind))

    def _trigger(self, node_id: str) -> FlowTrigger | None:
        return next((t for t in self._draft.triggers if t.id == node_id), None)

    def output_kind(self, node_id: str, field: str) -> str:
        """The kind of one orange output ("" if not known): a Value line, a declared output or a helper; for
        the whole result what the action says it gives (-> str = text), else what it gave last time."""
        if field == SETTINGS:
            return "object"
        last = field.rsplit(".", 1)[-1]
        if last.startswith(HELPER):
            return HELPERS.get(last[1:], ("", "", None))[1]
        node = self._draft.node(node_id)
        action = self.action(node.action) if node else None
        if action is None:
            return ""
        if action.value_lines:
            return self._line_kinds(node).get(field, "")
        if field:
            return action.outputs.get(field) or node.outputs.get(field, "")
        kind = KindCheck.of_annotation(inspect.signature(action.handler).return_annotation)
        if action.outputs and kind == "any":
            return "object"
        if kind != "any":  # a list with values of its own (Remove at position) stays a list
            return kind
        known, value = self.last_result(node_id)
        return kind_of(value) if known and value is not None else ""

    def wire_warnings(self, node: NodeDraft) -> dict[str, str]:
        """Field → warning, for wires that bring the wrong kind (text into a number field)."""
        action = self.action(node.action)
        parameters = box_parameters(action) if action else {}
        warnings = {}
        for name, value in node.params.items():
            source = box_source(value)
            if source and name in parameters:
                problem = KindCheck.problem(self.output_kind(*source),
                                            KindCheck.of_annotation(parameters[name].annotation))
                if problem:
                    warnings[name] = problem
        return warnings

    def wire_sources(self, node: NodeDraft) -> dict[str, str]:
        """Every other box's data dots, for "Wire from a box": ${box.n3} → "3 · Get model position", each also with
        its helpers (${box.n3.@keys} → "3 · Get model position · @keys = its keys")."""
        sources = {}
        for start in self.start_boxes():
            title = self.start_text(start)[0]
            for field, label in self.start_outputs(start):
                sources |= _with_helpers(box_ref(start, field), f"{title} · {label}", self._start_kind(start, field))
        for other in self._draft.nodes:
            if other.id != node.id:
                title = f"{short_id(other.id)} · {self.title(other.action)}"
                for field, label in self.data_outputs(other):
                    sources |= _with_helpers(box_ref(other.id, field), f"{title} · {label}" if field else title,
                                             self.output_kind(other.id, field))
        return sources

    def _start_kind(self, node_id: str, field: str) -> str:
        """A Start or Input dot's kind: an input's from its default, else from what the last start really gave.
        What a trigger gives (user, message, cost) is one plain value; an input without either isn't known."""
        for flow_input in self._draft.inputs:
            if node_id == INPUT and flow_input.name == field and flow_input.default not in (None, ""):
                return kind_of(understand(flow_input.default))  # typed by hand
        known, started = self.last_result(node_id)
        if known and isinstance(started, dict) and started.get(field) not in (None, ""):
            return kind_of(understand(started[field]))  # what a viewer typed: 5 is a number
        return "" if node_id == INPUT else "text"

    def field_name(self, node: NodeDraft, name: str) -> str:
        """A field's name on its row of the box: the one the form shows ("Compare with" for right). A line he
        named (named_lines) shows as he typed it: it is a key, e.g. Build object's (his 11-22)."""
        action = self.action(node.action)
        if action and action.named_lines and name in action.lines_named(node.params):
            return name
        return (action.labels.get(name) if action else None) or field_label(name)

    def field_text(self, node: NodeDraft, name: str) -> str:
        """A field's value for its row on the box, in short; "" while it is empty or a wire brings it."""
        value = node.params.get(name)
        if value in ("", None) or is_wire_in(value):
            return ""
        action = self.action(node.action)
        if action and name in action.editors:  # a box's own value: in short ("3 steps · 2.5 s")
            return EDITORS[action.editors[name]].text(value)
        return self.value_text(value)

    def summary(self, node: NodeDraft, wired: bool = True, rows: bool = False) -> str:
        """The box's settings in one line; wired=False leaves out the fields a wire fills, rows=True the
        fields that have a row of their own on the box (the box view: every dot is a row)."""
        if node.frozen is not None:
            return f"❄ frozen {node.frozen.at}: gives what it saved, doesn't run in the flow"
        action = self.action(node.action)
        parts = [f"⚠ {k}: {w}" for k, w in self.wire_warnings(node).items()]
        own_rows = set(self.data_inputs(node)) if rows else set()
        for key, value in node.params.items():
            if value in ("", None) or (not wired and is_wire_in(value)) or key in own_rows:
                continue
            if action and not action.shows(key, node.params):  # a field the chosen way doesn't use
                continue
            if action and key in {count_field(f) for f in (action.port_fields, action.entry_fields) if f}:
                continue  # the dots show how many
            if action and action.value_lines and key == line_kinds(action.value_lines):
                continue  # the lines' dots show their kinds
            if action and key in action.editors:  # a box's own value: in short ("3 steps · 2.5 s")
                parts.append(f"{key} = {EDITORS[action.editors[key]].text(value)}")
            elif action and key == action.value_lines and isinstance(value, dict):
                parts += [f"{name} = {self.value_text(line)}" for name, line in value.items()]
            else:
                parts.append(f"{key} = {self.value_text(value)}")
        return ", ".join(parts)

    def value_text(self, value: Any) -> str:
        """A field's value for a box or list line: wires and Live values by name instead of ${...}."""
        if value == WIRE_IN:
            return "(not wired)"
        source = box_source(value)
        if source and source[0] in self.start_boxes():
            title = self.start_text(source[0])[0]
            return f"⟵ {title} · {source[1]}" if source[1] else f"⟵ {title}"
        if source:
            other = self._draft.node(source[0])
            name = self.title(other.action).split(" · ")[-1] if other else "?"
            return f"⟵ {short_id(source[0])} {name}" + (f" · {source[1]}" if source[1] else "")
        live = LIVE.fullmatch(value) if isinstance(value, str) else None
        if live:
            action = self.action(live.group(1))
            return f"⚡ {action.title if action else live.group(1)}{live.group(2)}"
        return str(value)

    def _line_kinds(self, node: NodeDraft) -> dict[str, str]:
        """A Value box's lines with their kinds: the one picked for it, else what a typed one holds ("" for one
        with ${...} in it)."""
        field = self.action(node.action).value_lines
        lines, picked = node.params.get(field), node.params.get(line_kinds(field))
        picked = picked if isinstance(picked, dict) else {}
        return {name: _picked_kind(picked[name]) if picked.get(name) in KINDS else
                "" if isinstance(line, str) and PLACEHOLDER.search(line) else kind_of(understand(line))
                for name, line in lines.items()} if isinstance(lines, dict) else {}

    def forget_results(self) -> int:
        """Clear debug: the boxes' last results of this flow go (its Start and Input boxes keep theirs)."""
        return self._runner.forget(self._draft.to_flow()) if self._draft.name else 0

    def last_result(self, node_id: str) -> tuple[bool, Any]:
        """(True, what the box gave last time: Test box, Test run or a real run; a frozen box what it saved) or
        (False, None)."""
        node = self._draft.node(node_id)
        if node is not None and node.frozen is not None:
            return True, node.frozen.value
        return self._runner.last_result(self._draft.name, node_id) if self._draft.name else (False, None)


def _with_helpers(ref: str, label: str, kind: str) -> dict[str, str]:
    """A data dot for the field's list, followed by the helpers that fit its kind:
    ${box.n3.@count} → "3 · Get rewards · @count = how many"."""
    return {ref: label} | {ref[:-1] + f".{HELPER}{name}}}": f"{label} · {HELPER}{name} = {HELPERS[name][0]}"
                           for name in helpers_for(kind)}


def short_id(node_id: str) -> str:
    """The number a box shows: "3" for n3."""
    return node_id[1:] if node_id[:1] == "n" and node_id[1:].isdigit() else node_id


def _gives_result(action: RegisteredAction) -> bool:
    """False for an action that gives nothing back (-> None) or picks an output (If, For each, Ask yes/no)."""
    if action.ports:
        return False
    returns = inspect.signature(action.handler).return_annotation
    return returns not in (None, "None", type(None)) and "AsyncIterator" not in str(returns)


def box_parameters(action: RegisteredAction) -> dict[str, inspect.Parameter]:
    return {p.name: p for p in inspect.signature(action.handler).parameters.values()
            if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)}


def _short(value: Any) -> str:
    """A saved value on a frozen box's dot: short (a long text or a list is cut)."""
    text = str(value)
    return text if len(text) <= 18 else text[:17] + "…"



DOT_KINDS = {"number": "number", "whole_number": "number", "yes_no": "yes/no", "list": "list", "object": "object"}


def _picked_kind(kind: str) -> str:
    """The dot kind of a Value line with a kind picked; text for the rest (a colour, a file's path)."""
    return DOT_KINDS.get(kind, "text")
