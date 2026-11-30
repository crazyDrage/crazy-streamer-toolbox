import json
from dataclasses import replace
from typing import Any

from streamer_toolbox.core.data.box_value import to_number
from streamer_toolbox.core.flows.box_wire import box_source
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_trigger import FlowTrigger
from streamer_toolbox.core.flows.flow_wire import INPUT, START, FlowWire
from streamer_toolbox.core.learn.box_names import BoxNames

SHORT = 60  # a longer setting is shown cut
SEP = "|"


class FlowParts:
    """What a flow is made of, as parts a practice ticks off one by one, each with a key that stays the same
    while the flow is edited (the ids of the flow's own boxes):

    - "trigger|t1" (the trigger is there), "match|t1|message" (one of its settings)
    - "box|n1" (the box is there), "set|n1|highest" (a setting typed into it that isn't the default)
    - "wire|n1|done|n3|" (a run wire: from, port, to, the dot it ends at), "value|n2|number" (the field takes
      a value wire, from the box the flow has it from)

    match() finds which box of another flow (the learner's) is which box of this one: the box of the same kind
    that agrees most with it, so ids and the order things were built in don't matter."""

    def __init__(self, target: Flow, names: BoxNames) -> None:
        self.target = target
        self._names = names
        self._nodes = {n.id: n for n in target.nodes}
        self._triggers = {t.id: t for t in target.triggers}
        self.order = self._run_order()
        self._seen: tuple[Flow, dict[str, str]] | None = None

    # --- the parts

    def groups(self) -> list[tuple[str, list[str]]]:
        """Every part, by the trigger or box whose step it is when the steps are made from the flow alone
        (in the order it runs; a wire goes with the later of its two boxes, both are there by then)."""
        place = {node_id: i for i, node_id in enumerate(self.order)}
        groups: dict[str, list[str]] = {t.id: [f"trigger{SEP}{t.id}", *(f"match{SEP}{t.id}{SEP}{k}" for k in
                                                                        self._matches(t))]
                                        for t in self.target.triggers}
        for node_id in self.order:
            groups[node_id] = [f"box{SEP}{node_id}", *(f"set{SEP}{node_id}{SEP}{k}" for k, _ in
                                                       self._settings(self._nodes[node_id]))]
        for wire in self.target.wires:
            ends = [e for e in (wire.source, wire.target) if e in place]
            if ends:
                groups[max(ends, key=place.get)].append(self._wire_key(wire))
        for node_id in self.order:
            for key in self._value_keys(self._nodes[node_id]):
                source = box_source(self._nodes[node_id].params[key])[0]
                ends = [e for e in (source, node_id) if e in place]
                groups[max(ends, key=place.get)].append(f"value{SEP}{node_id}{SEP}{key}")
        return list(groups.items())

    def keys(self) -> list[str]:
        return [key for _, keys in self.groups() for key in keys]

    def text(self, key: str) -> str | None:
        """What to do for the part (Markdown); None: the flow has no such part (any more)."""
        kind, *rest = key.split(SEP)
        try:
            if kind == "trigger" and rest[0] in self._triggers:
                return f"Add trigger **{self._names.trigger(self._triggers[rest[0]].kind)}**"
            if kind == "match" and rest[1] in self._matches(self._triggers.get(rest[0])):
                return f"{rest[1].replace('_', ' ').capitalize()}: `{_shown(self._triggers[rest[0]].match[rest[1]])}`"
            if kind == "box" and rest[0] in self._nodes:
                return f"Add a **{self._names.box(self._nodes[rest[0]].action)}** box"
            if kind == "set" and rest[0] in self._nodes and rest[1] in dict(self._settings(self._nodes[rest[0]])):
                node = self._nodes[rest[0]]
                return f"{self.name(node.id)}: **{self._names.field(node.action, rest[1])}** `{_shown(node.params[rest[1]])}`"
            if kind == "wire" and (wire := self._wire(rest)) is not None:
                port = "" if wire.port in ("out", "done") else f" ({wire.port.replace('_', ' ')})"
                entry = f" (its {wire.entry} dot)" if wire.entry else ""
                return f"Run wire: **{self.name(wire.source)}**{port} → **{self.name(wire.target)}**{entry}"
            if kind == "value" and rest[0] in self._nodes and rest[1] in self._value_keys(self._nodes[rest[0]]):
                node = self._nodes[rest[0]]
                source, field = box_source(node.params[rest[1]])
                dot = f"`{field}` dot" if field else "value dot"
                return (f"Value wire: **{self.name(source)}**'s {dot} → **{self.name(node.id)}**'s "
                        f"**{self._names.field(node.action, rest[1])}**")
        except IndexError:
            return None
        return None

    def there(self, key: str, flow: Flow) -> bool:
        """The part is in the other flow (the learner's), by match()."""
        match = self.match(flow)
        kind, *rest = key.split(SEP)
        if kind == "trigger":
            return rest[0] in match
        if kind == "match":
            mine = next((t for t in flow.triggers if t.id == match.get(rest[0])), None)
            want = self._triggers.get(rest[0])
            return mine is not None and want is not None and _same(mine.match.get(rest[1]), want.match.get(rest[1]))
        if kind == "box":
            return flow.node(match.get(rest[0], "")) is not None
        if kind == "set":
            box, node = flow.node(match.get(rest[0], "")), self._nodes.get(rest[0])
            return box is not None and node is not None and self._set(box, node, rest[1])
        if kind == "wire":
            wire = self._wire(rest)
            return wire is not None and self._wire_there(flow, match, wire)
        if kind == "value":
            return rest[0] in self._nodes and self._value_there(flow, match, rest[0], rest[1])
        return False

    def name(self, node_id: str) -> str:
        """A box's name, numbered when the flow has more than one of its kind ("Show message 2")."""
        if node_id == START:
            return "Start"
        if node_id == INPUT:
            return "Inputs"
        if node_id in self._triggers:
            return self._names.trigger(self._triggers[node_id].kind)
        node = self._nodes.get(node_id)
        if node is None:
            return node_id
        same = [i for i in self.order if self._nodes[i].action == node.action]
        label = self._names.box(node.action)
        return f"{label} {same.index(node_id) + 1}" if len(same) > 1 else label

    def owner(self, key: str) -> str:
        """The box (or trigger) the part is about: the one whose step it is when made from the flow."""
        return next((owner for owner, keys in self.groups() if key in keys), "")

    def help(self, node_id: str) -> str:
        node = self._nodes.get(node_id)
        return self._names.help(node.action) if node else ""

    def trigger_name(self, trigger_id: str) -> str:
        trigger = self._triggers.get(trigger_id)
        return self._names.trigger(trigger.kind) if trigger else trigger_id

    def actions(self) -> frozenset[str]:
        return frozenset(n.action for n in self.target.nodes)

    # --- which box is which

    def match(self, flow: Flow) -> dict[str, str]:
        """This flow's box (and trigger) ids → the other flow's ids of the same ones (START, INPUT: same)."""
        if self._seen is not None and self._seen[0] is flow:
            return self._seen[1]
        match = {START: START, INPUT: INPUT}
        used: set[str] = set()
        for trigger in self.target.triggers:
            options = [t for t in flow.triggers if t.kind == trigger.kind and t.id not in used]
            if options:
                best = max(options, key=lambda t: sum(_same(t.match.get(k), v) for k, v in trigger.match.items()))
                match[trigger.id] = best.id
                used.add(best.id)
        for node_id in self.order:
            node = self._nodes[node_id]
            options = [n for n in flow.nodes if n.action == node.action and n.id not in used]
            if options:
                best = max(options, key=lambda n: self._agrees(node, n, flow, match))
                match[node_id] = best.id
                used.add(best.id)
        self._seen = (flow, match)
        return match

    def _agrees(self, node: FlowNode, mine: FlowNode, flow: Flow, match: dict[str, str]) -> int:
        tried = {**match, node.id: mine.id}
        return (sum(self._set(mine, node, k) for k, _ in self._settings(node)) +
                sum(self._wire_there(flow, tried, w) for w in self.target.wires if w.target == node.id) +
                sum(self._value_there(flow, tried, node.id, k) for k in self._value_keys(node)))

    # --- inside

    def _settings(self, node: FlowNode) -> list[tuple[str, Any]]:
        """The settings typed into the box (not wired, not empty, not the default)."""
        return [(k, v) for k, v in node.params.items()
                if v not in ("", None) and box_source(v) is None and v != "${box}"
                and not _same(self._names.default(node.action, k), v)]

    def _set(self, box: FlowNode, node: FlowNode, key: str) -> bool:
        return key in node.params and _same(box.params.get(key, self._names.default(node.action, key)),
                                            node.params[key])

    @staticmethod
    def _matches(trigger: FlowTrigger | None) -> list[str]:
        """A trigger's settings a learner sets (not an id the editor keeps by itself)."""
        if trigger is None:
            return []
        return [k for k, v in trigger.match.items() if v not in ("", None) and not k.endswith("_id")]

    @staticmethod
    def _value_keys(node: FlowNode) -> list[str]:
        return [k for k, v in node.params.items() if box_source(v) is not None]

    @staticmethod
    def _wire_key(wire: FlowWire) -> str:
        return SEP.join(("wire", wire.source, wire.port, wire.target, wire.entry))

    def _wire(self, rest: list[str]) -> FlowWire | None:
        wire = FlowWire(*rest[:4]) if len(rest) >= 4 else None
        return wire if wire in self.target.wires else None

    @staticmethod
    def _wire_there(flow: Flow, match: dict[str, str], wire: FlowWire) -> bool:
        mine = replace(wire, source=match.get(wire.source, ""), target=match.get(wire.target, ""))
        return "" not in (mine.source, mine.target) and mine in flow.wires

    def _value_there(self, flow: Flow, match: dict[str, str], node_id: str, key: str) -> bool:
        box = flow.node(match.get(node_id, ""))
        wired = box_source(self._nodes[node_id].params.get(key))
        if box is None or wired is None:
            return False
        source, field = wired
        return source in match and box_source(box.params.get(key)) == (match[source], field)

    def _run_order(self) -> list[str]:
        """The boxes in the order they run (from Start, then each trigger), a box's value sources before it."""
        order: list[str] = []
        visiting: set[str] = set()

        def add(node_id: str) -> None:
            if node_id in order or node_id in visiting or node_id not in self._nodes:
                return
            visiting.add(node_id)
            for key in self._value_keys(self._nodes[node_id]):
                add(box_source(self._nodes[node_id].params[key])[0])
            visiting.discard(node_id)
            order.append(node_id)

        queue, seen = [START, *(t.id for t in self.target.triggers)], set()
        while queue:
            here = queue.pop(0)
            for wire in self.target.wires:
                if wire.source == here and wire.target not in seen:
                    seen.add(wire.target)
                    add(wire.target)
                    queue.append(wire.target)
        for node in self.target.nodes:
            add(node.id)
        return order


def _same(have: Any, want: Any) -> bool:
    """The same setting: numbers by value (6 = "6" = 6.0), yes / no by meaning, text as typed (spaces around
    don't count)."""
    if have is None or want is None:
        return have is want
    numbers = to_number(have), to_number(want)
    if None not in numbers:
        return numbers[0] == numbers[1]
    if isinstance(have, bool) or isinstance(want, bool):
        return str(have).strip().casefold() == str(want).strip().casefold()
    if isinstance(have, (dict, list)) or isinstance(want, (dict, list)):
        return have == want
    return str(have).strip() == str(want).strip()


def _shown(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
    text = text.replace("`", "'").replace("\n", " ")
    return text if len(text) <= SHORT else text[:SHORT - 1] + "…"
