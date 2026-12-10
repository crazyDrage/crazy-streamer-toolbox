from collections.abc import Callable
from html import escape
from typing import Any

from streamer_toolbox.core.flows.box_wire import SETTINGS, box_ref, box_source, is_wire_in
from streamer_toolbox.core.flows.flow_wire import INPUT, START, FlowWire
from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft
from streamer_toolbox.gui.components.flow_editor.node_draft import NodeDraft
from streamer_toolbox.gui.components.not_tested_mark import NOT_TESTED

ROW = 24  # px: one row of a box, and one dot with its margins
SETTINGS_GAP = 12  # px between a box's last row and its `settings` dot (his 12-08: "with a bit of distance")
START_ID = 1
# auto placement: columns leave room for the dot names outside the boxes; a column stacks by each box's height
LEFT, TOP, COLUMN, GAP = 20, 20, 330, 40
DOT, BOX = 24, 70  # one row of a box (a dot and its name, flow_boxes.css), a box with the title row only

DataInputs = Callable[[NodeDraft], list[str]]
DataOutputs = Callable[[NodeDraft], list[tuple[str, str]]]


class DrawflowGraph:
    """Turns a flow into Drawflow's import data and reads the edited graph back.

    Run dots: every box has one input dot (left, the first), then one per entry (a Loop's "stop"; entries_of),
    and one output dot per port (right): one "done" dot, or "then" and "else" for an If. One output may be wired
    to several boxes: those run at the same time.
    Data dots (orange) come after them: on the left one per field (data_inputs_of), on the right the box's
    result, its known keys or a Value box's lines (data_outputs_of). A data wire sets the field it ends at to
    ${box.<id>} / ${box.<id>.<field>}; taking the wire away empties the field. Each box remembers the wires it
    was drawn with (data.wired), so read() can tell a change on the canvas from one made in the form since.

    A box is drawn as rows, one per dot, so every dot has its name next to it inside the box: the title's row
    has the run dots (and the first output's name when there are several), then a row per further dot: on the
    left a field's name and value, on the right an output's name. A box that only gives values (data_only_of)
    keeps its run dots in place but hidden (tb-data-only), and read() drops any run wire to or from it. A box with
    lines (lines_of: Choose value's value_1, value_2, ...) has no normal run dot (tb-lines-in) but one per line
    (they are among its entries); a wire saved into the normal one is drawn into the first line's. Its dots are
    shown in pairs, each line's run dot above its value (his round 54): data.order_in has the input numbers in
    the order they are shown (flow_boxes.js sets it), the rows follow the same order.
    The boxes every flow has without adding them (his round 63), drawn from the draft itself: Manual Start, a
    Start box per trigger (its id; deleting it on the canvas takes the trigger away) and the Input box (the
    inputs as orange dots, no run wire). They have no dots on the left; start_text gives their title and line,
    start_outputs their orange dots. data.special tells flow_boxes.js which one it is ("start", "trigger",
    "input").
    A box without a saved spot is placed by how many wires it is from a Start box (columns), stacked when several
    share a column; Start boxes and Input stack in the first column.
    """

    def __init__(self, ports_of: Callable[[str, dict], tuple[str, ...]], title_of: Callable[[str], str],
                 data_inputs_of: DataInputs = lambda node: [], data_outputs_of: DataOutputs = lambda node: [],
                 summary_of: Callable[[NodeDraft], str] | None = None,
                 start_outputs: Callable[[str], list[tuple[str, str]]] = lambda node_id: [],
                 start_text: Callable[[str], tuple[str, str]] = lambda node_id: (node_id, ""),
                 entries_of: Callable[[NodeDraft], list[str]] = lambda node: [],
                 value_of: Callable[[NodeDraft, str], str] = lambda node, name: "",
                 name_of: Callable[[NodeDraft, str], str] = lambda node, name: name.replace("_", " "),
                 data_only_of: Callable[[NodeDraft], bool] = lambda node: False,
                 lines_of: Callable[[NodeDraft], list[str]] = lambda node: [],
                 untested_of: Callable[[NodeDraft], bool] = lambda node: False,
                 start_untested: Callable[[str], bool] = lambda node_id: False) -> None:
        self._start_untested = start_untested
        self._untested_of = untested_of  # the "not tested yet" flask after the title (his 11-25)
        self._start_text = start_text
        self._data_only_of = data_only_of
        self._lines_of = lines_of
        self._value_of = value_of
        self._name_of = name_of
        self._ports_of = ports_of
        self._title_of = title_of
        self._data_inputs_of = data_inputs_of
        self._data_outputs_of = data_outputs_of
        self._start_outputs = start_outputs
        self._entries_of = entries_of
        self._summary_of = summary_of or (lambda node: ", ".join(
            f"{k} = {v}" for k, v in node.params.items() if v not in ("", None) and not is_wire_in(v)))

    def _dot_rows(self, node: NodeDraft) -> int:
        """How many dots the taller side of the box has (it grows with them); the `settings` dot has a row of its
        own below them all."""
        data_out = self._data_outputs_of(node)
        settings = bool(data_out) and data_out[-1][0] == SETTINGS
        inputs = 1 + len(self._entries_of(node)) + len(self._data_inputs_of(node))
        outputs = len(self._ports_of(node.action, node.params)) + len(data_out) - settings
        return max(inputs, outputs) + settings

    def _settings_push(self, node: NodeDraft, ports: int, data_out: list[tuple[str, str]]) -> int:
        """How far (px) the `settings` dot moves down from where it would sit, to its own row at the bottom of
        the box after a small gap; 0 when the box has none."""
        if not data_out or data_out[-1][0] != SETTINGS:
            return 0
        rows = self._dot_rows(node) - 1  # its own row: the dots' rows run from 0 (the title's)
        return (rows - (ports + len(data_out) - 1)) * ROW + SETTINGS_GAP

    @staticmethod
    def node_id(index: int) -> int:
        return index + 2

    def build(self, draft: FlowDraft) -> dict[str, Any]:
        starts = _starts(draft)
        spots = _default_spots(draft, {n.id: self._dot_rows(n) for n in draft.nodes}, starts)
        numbers = {n.id: self.node_id(i) for i, n in enumerate(draft.nodes)}
        numbers |= {START: START_ID} | {box: len(draft.nodes) + 2 + i for i, box in enumerate(starts[1:] + [INPUT])}
        nodes = {}
        top = TOP
        for box in [*starts, INPUT]:
            title, detail = self._start_text(box)
            gives = self._start_outputs(box)
            spot = self._start_spot(draft, box) or (LEFT, top)
            top = spot[1] + max(BOX, DOT * (1 + len(gives))) + GAP + (DOT if detail else 0)
            special = "input" if box == INPUT else "start" if box == START else "trigger"
            nodes[str(numbers[box])] = _node(numbers[box], box, self.start_html(box), spot, 0, 1 + len(gives),
                                             self.start_css(box))
            nodes[str(numbers[box])]["data"].update(ports=["out"], entries=[], data_in=[], lines_in=[],
                                                    data_out=[f for f, _ in gives], special=special,
                                                    labels_out=[label for _, label in gives], tag=title)
        for index, node in enumerate(draft.nodes):
            number = self.node_id(index)
            ports = self._ports_of(node.action, node.params)
            entries = self._entries_of(node)
            data_in = self._data_inputs_of(node)
            data_out = self._data_outputs_of(node)
            nodes[str(number)] = _node(number, node.id, self.html(node), node.box or spots[node.id],
                                       1 + len(entries) + len(data_in), len(ports) + len(data_out), self.css(node))
            # flow_boxes.js colours and labels the dots and wires; read() maps dots back by these names
            nodes[str(number)]["data"].update(ports=list(ports), entries=list(entries), data_in=data_in,
                                              data_out=[f for f, _ in data_out],
                                              labels_out=[label for _, label in data_out], tag=self._tag(node),
                                              port_labels=[_port_label(node, port) for port in ports],
                                              lines_in=self._lines_of(node),
                                              order_in=self._order_in(node, entries, data_in),
                                              settings_push=self._settings_push(node, len(ports), data_out))
        for wire in draft.wires:
            source, target = numbers.get(wire.source), numbers.get(wire.target)
            ports = self._ports(draft, wire.source)
            if source is None or target is None or wire.port not in ports:
                continue
            entries = nodes[str(target)]["data"].get("entries", [])
            entry = wire.entry
            if not entry and nodes[str(target)]["data"].get("lines_in"):
                entry = self._lines_of(draft.node(wire.target))[0]  # the normal run dot counts as the first line
            if entry and entry not in entries:
                continue
            _connect(nodes, source, ports.index(wire.port) + 1, target, 2 + entries.index(entry) if entry else 1)
        for node in draft.nodes:  # data wires, from the fields that name a box
            target = nodes[str(numbers[node.id])]
            first = 2 + len(target["data"]["entries"])  # the first data dot
            for index, name in enumerate(target["data"]["data_in"]):
                value = node.params.get(name)
                wired = box_source(value)
                source = nodes.get(str(numbers.get(wired[0], 0))) if wired else None
                dot = _dot(source["data"], wired[1]) if source else None
                if dot is not None:
                    _connect(nodes, source["id"], dot, target["id"], index + first)
                    target["data"].setdefault("wired", {})[name] = value
        return {"drawflow": {"Home": {"data": nodes}}}

    def start_html(self, box: str) -> str:
        """The inside of a Start box or the Input box."""
        title, detail = self._start_text(box)
        return _html(title, right=[(label, "") for _, label in self._start_outputs(box)], detail=detail, box_id=box,
                     untested=self._start_untested(box))

    @staticmethod
    def start_css(box: str) -> str:
        return "tb-start" + (" tb-data-only tb-input-box" if box == INPUT else "")  # Input: its run dot hidden

    @staticmethod
    def _start_spot(draft: FlowDraft, box: str) -> tuple[float, float] | None:
        if box == START:
            return draft.start_box
        if box == INPUT:
            return draft.input_box
        trigger = draft.trigger(box)
        return trigger.box if trigger else None

    def html(self, node: NodeDraft) -> str:
        extra = f"→ {node.save_as}" if node.save_as else ""
        ports = self._ports_of(node.action, node.params)
        names = [(_port_label(node, port) or port, f"tb-port-{port}") for port in ports] if len(ports) > 1 else []
        lines = self._lines_of(node)
        left = [(self._name_of(node, entry), "tb-line-in", "") if entry in lines
                else (entry, f"tb-entry tb-entry-{entry}", "") for entry in self._entries_of(node)]
        left += [(self._name_of(node, name), "", self._value_of(node, name)) for name in self._data_inputs_of(node)]
        order = self._order_in(node, self._entries_of(node), self._data_inputs_of(node))
        if order:  # the rows in the order the dots are shown (input_1 is the title's row)
            left = [left[number - 2] for number in order[1:]]
        right = names[1:] if names else [("", "")] * (len(ports) - 1)
        data_out = self._data_outputs_of(node)
        settings = bool(data_out) and data_out[-1][0] == SETTINGS
        right += [(label, "") for _, label in data_out[:len(data_out) - settings]]
        # a box with extra run dots (Loop: stop, switch) names its own one too: start (his round 55)
        started = any(entry not in lines for entry in self._entries_of(node))
        title = self._title_of(node.action) + ("" if node.enabled else " (off)") + (" ❄" if node.frozen else "")
        return _html(title, names[0] if names else None,
                     left, right, self._summary_of(node), node.note, extra, "start" if started else "", node.id,
                     self._untested_of(node), settings)

    def _order_in(self, node: NodeDraft, entries: list[str], data_in: list[str]) -> list[int]:
        """A box with lines: its input numbers in the order they are shown, each line's run dot followed by its
        value's dot, then the other data dots; [] for other boxes (shown as they are numbered)."""
        lines = self._lines_of(node)
        if not lines:
            return []
        first = 2 + len(entries)  # the first data dot
        order = [1] + [number for number, entry in enumerate(entries, 2) if entry not in lines]
        for line in lines:
            if line in entries:
                order.append(2 + entries.index(line))
            if line in data_in:
                order.append(first + data_in.index(line))
        return order + [first + i for i, name in enumerate(data_in) if first + i not in order]

    def _tag(self, node: NodeDraft) -> str:
        """How short wire ends name the box: "2 Video info"."""
        number = node.id[1:] if node.id[:1] == "n" and node.id[1:].isdigit() else node.id
        return f"{number} {self._title_of(node.action).split(' · ')[-1]}"

    def css(self, node: NodeDraft) -> str:
        return "tb-step" + ("" if node.enabled else " tb-off") + (" tb-data-only" if self._data_only_of(node) else "") \
            + (" tb-frozen" if node.frozen else "") \
            + (" tb-lines-in" if self._lines_of(node) else "")

    def read(self, export: dict[str, Any], draft: FlowDraft) -> None:
        """Positions, deleted boxes (a trigger's Start box: the trigger) and both kinds of wires, mapped by the
        dot names the graph was drawn with (the form may have changed a box's dots since). Manual Start and Input
        can't go: deleted, they come back."""
        nodes = export["drawflow"]["Home"]["data"]
        by_number = {int(k): v["data"]["node"] for k, v in nodes.items()}
        kept = set(by_number.values())
        draft.nodes = [n for n in draft.nodes if n.id in kept]
        draft.triggers = [t for t in draft.triggers if t.id in kept]
        starts = {START, INPUT, *(t.id for t in draft.triggers)}
        wires = []
        for number, data in nodes.items():
            source = by_number[int(number)]
            node = draft.node(source)
            spot = (float(data["pos_x"]), float(data["pos_y"]))
            if node is not None:
                node.box = spot
            elif source == START:
                draft.start_box = spot
            elif source == INPUT:
                draft.input_box = spot
            elif draft.trigger(source) is not None:
                draft.set_trigger(source, box=spot)
            ports = [] if source == INPUT else data["data"].get("ports") or list(self._ports(draft, source))
            for output, links in data["outputs"].items():
                index = int(output.split("_")[1]) - 1
                if index >= len(ports):
                    continue
                for link in links["connections"]:
                    target = by_number.get(int(link["node"]))
                    dot = int(link["output"].split("_")[1])
                    entries = nodes.get(str(link["node"]), {}).get("data", {}).get("entries", [])
                    if not target or target in starts or dot > 1 + len(entries):
                        continue  # a data dot
                    if self._only_data(draft, source) or self._only_data(draft, target):
                        continue  # a box that only gives values has no run wire
                    wires.append(FlowWire(source, ports[index], target, entries[dot - 2] if dot > 1 else ""))
            if node is not None:
                self._read_data_wires(data, node, nodes, by_number)
        draft.wires = list(dict.fromkeys(wires))

    @staticmethod
    def _read_data_wires(data: dict[str, Any], node: NodeDraft, nodes: dict[str, Any],
                         by_number: dict[int, str]) -> None:
        first = 2 + len(data["data"].get("entries", []))  # the first data dot
        drawn = data["data"].get("wired", {})
        for index, name in enumerate(data["data"].get("data_in", [])):
            if name in drawn and not is_wire_in(node.params.get(name)):
                continue  # switched to another source since it was drawn
            links = data["inputs"].get(f"input_{index + first}", {}).get("connections", [])
            if not links and name not in drawn:
                continue  # no wire before, none now: the field keeps what it has
            value = ""  # the wire was taken away: the field is free again
            source = nodes.get(str(links[-1]["node"])) if links else None
            if source is not None:
                value = node.params.get(name)
                dot = int(links[-1]["input"].split("_")[1])
                ports, fields = source["data"].get("ports", []), source["data"].get("data_out", [])
                if len(ports) < dot <= len(ports) + len(fields):
                    value = box_ref(by_number[int(source["id"])], fields[dot - len(ports) - 1])
                    old = box_source(node.params.get(name))
                    if old and old[0] == by_number[int(source["id"])] and _dot(source["data"], old[1]) == dot:
                        value = node.params[name]  # e.g. ${box.n1.y} drawn from n1's result dot: keep the .y
            node.params[name] = value

    def _only_data(self, draft: FlowDraft, node_id: str) -> bool:
        node = draft.node(node_id)
        return node is not None and self._data_only_of(node)

    def _ports(self, draft: FlowDraft, node_id: str) -> tuple[str, ...]:
        if node_id == START or draft.trigger(node_id) is not None:
            return ("out",)
        if node_id == INPUT:
            return ()
        node = draft.node(node_id)
        return self._ports_of(node.action, node.params) if node else ()


def _dot(data: dict[str, Any], field: str) -> int | None:
    """The output dot number (from 1) that gives a field: its own dot (a declared output, a Value line), else the
    result dot."""
    fields = data.get("data_out", [])
    offset = len(data.get("ports", []))
    if field in fields:
        return offset + fields.index(field) + 1
    return offset + fields.index("") + 1 if "" in fields else None


def _connect(nodes: dict[str, Any], source: int, output: int, target: int, input_: int) -> None:
    nodes[str(source)]["outputs"][f"output_{output}"]["connections"].append(
        {"node": str(target), "output": f"input_{input_}"})
    nodes[str(target)]["inputs"][f"input_{input_}"]["connections"].append(
        {"node": str(source), "input": f"output_{output}"})


def _starts(draft: FlowDraft) -> list[str]:
    """Manual Start first, then a Start box per trigger."""
    return [START, *(t.id for t in draft.triggers)]


def _default_spots(draft: FlowDraft, dot_rows: dict[str, int],
                   starts: list[str]) -> dict[str, tuple[float, float]]:
    depth: dict[str, int] = {}
    todo = [(start, 0) for start in starts]
    while todo:
        current, level = todo.pop(0)
        for wire in draft.wires:
            if wire.source == current and wire.target not in depth:
                depth[wire.target] = level + 1
                todo.append((wire.target, level + 1))
    last = max(depth.values(), default=0) + 1
    tops: dict[int, float] = {}
    spots = {}
    for node in draft.nodes:
        column = depth.get(node.id, last)
        top = tops.get(column, TOP)
        tops[column] = top + max(BOX, DOT * dot_rows.get(node.id, 1)) + GAP
        spots[node.id] = (LEFT + COLUMN * column, top)
    return spots


def _node(number: int, node_id: str, html: str, pos: tuple[float, float], inputs: int, outputs: int,
          css: str) -> dict[str, Any]:
    return {"id": number, "name": node_id, "data": {"node": node_id}, "class": css, "html": html,
            "typenode": False,
            "inputs": {f"input_{i + 1}": {"connections": []} for i in range(inputs)},
            "outputs": {f"output_{i + 1}": {"connections": []} for i in range(outputs)},
            "pos_x": pos[0], "pos_y": pos[1]}


def _out(cell: tuple[str, str] | None) -> str:
    return f'<span class="tb-out {cell[1]}" title="{escape(cell[0])}">{escape(cell[0])}</span>' if cell else ""


def _port_label(node: NodeDraft, port: str) -> str:
    """A Switch case's dot shows what it matches ("ra, right_arm"), other dots their name ("" = the name)."""
    value = node.params.get(port)
    if not isinstance(value, str) or not value.strip() or "${" in value:
        return ""
    return value if len(value) <= 18 else value[:17] + "…"


def _flask() -> str:
    return f'<i class="material-icons tb-untested" title="{escape(NOT_TESTED)}">science</i>'


def _html(title: str, head: tuple[str, str] | None = None, left: list[tuple[str, str, str]] | None = None,
          right: list[tuple[str, str]] | None = None, detail: str = "", note: str = "", extra: str = "",
          run_dot: str = "", box_id: str = "", untested: bool = False, settings: bool = False) -> str:
    """A box's inside: the title's row, then one row per dot. left: (name, css, value) per dot on the left after
    the run dot, which is named `run_dot` in the title's row if given; right: (name, css) per dot on the right
    after the first one, whose name is `head`. box_id shows in front of the title (his round 83: errors and
    ${box.n3.url} name boxes by it); untested: the flask after it (his 11-25); settings: the `settings` dot's
    row at the bottom, after a gap (its dot is moved there by flow_boxes.js, data.settings_push)."""
    left, right = left or [], right or []
    named = f'<span class="tb-run-dot tb-entry-{escape(run_dot)}">{escape(run_dot)}</span>' if run_dot else ""
    if box_id:
        named += f'<span class="tb-box-id" title="box {escape(box_id)}">{escape(box_id)}</span>'

    parts = [f'<div class="tb-row tb-head">{named}<span class="tb-title" title="{escape(title)}">{escape(title)}'
             f'</span>{_flask() if untested else ""}{_out(head)}</div>']
    for index in range(max(len(left), len(right))):
        name, css, value = left[index] if index < len(left) else ("", "", "")
        shown = f'{escape(name)}<span class="tb-value"> = {escape(value)}</span>' if value else escape(name)
        parts.append(f'<div class="tb-row">'
                     f'<span class="tb-in {css}" title="{escape(name + (" = " + value if value else ""))}">{shown}'
                     f'</span>{_out(right[index] if index < len(right) else None)}</div>')
    if settings:
        parts.append(f'<div class="tb-settings-gap" style="height: {SETTINGS_GAP}px"></div>'
                     f'<div class="tb-row"><span class="tb-in"></span>{_out(("settings", "tb-settings-out"))}</div>')
    for text, css in ((detail, "tb-detail"), (extra, "tb-save"), (note, "tb-note")):
        if text:
            parts.append(f'<div class="{css}">{escape(text)}</div>')
    return "".join(parts)
