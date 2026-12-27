import asyncio
import inspect
import logging
import re
from collections.abc import Callable
from typing import Any

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.actions.numbered_fields import count_field
from streamer_toolbox.core.data.box_value import understand
from contextvars import ContextVar

from streamer_toolbox.core.flows.box_signals import ALONGSIDE, ALWAYS, NEXT, BoxSignals
from streamer_toolbox.core.flows.box_wire import SETTINGS, WIRE_IN, field_of
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_input import FlowInput
from streamer_toolbox.core.flows.flow_gate import FlowGate
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_run import FlowRun
from streamer_toolbox.core.flows.flow_skipped import FlowSkipped
from streamer_toolbox.core.flows.flow_step_error import FlowStepError
from streamer_toolbox.core.flows.flow_stopped import FlowStopped
from streamer_toolbox.core.flows.flow_wire import DONE, INPUT, START
from streamer_toolbox.core.flows.started_by import FROM, FROM_FLOW, FROM_TEST, ID, started_by
from streamer_toolbox.core.flows.current_box import current_box, started_at
from streamer_toolbox.core.flows.retrigger import ON_RETRIGGER
from streamer_toolbox.core.values.value_kinds import ValueKinds, line_kinds
from streamer_toolbox.core.variables.variable_store import VariableStore
from streamer_toolbox.core.variables.boxes.variable_box import keep_in_group

log = logging.getLogger(__name__)
PLACEHOLDER = re.compile(r"\$\{(event|input|var|get|box)\.([\w.@]+)\}")  # @ = a helper (${box.n3.@keys})
# what a start gives back when it only stretched the Wait box of a run that was already going
NO_FOLDER = "No folder"  # the Add box sub group of flows outside a folder
KINDS = ValueKinds()  # the kinds a flow's input can have (the global ones: sound, image, number, yes_no, ...)
STRETCHED = {"box": START, "action": "flow.stretched", "result": "stretched the wait of the running flow"}
MAX_RUNS = 500  # box runs per flow run (per round of a Repeat / For each / Loop); stops a wire loop
KEEP_RESULTS = 1000  # a Loop running for hours keeps only its latest box results
TEST_PORTS = 20  # Test box on a For each / Loop: the first ports it would fire
# the box values of one round that runs alongside the next (For each with its next dot wired): its boxes read
# their own round's values, not those of the round that started after it
_ROUND: ContextVar[dict[str, Any] | None] = ContextVar("flow_round", default=None)


class FlowRunner:
    """Runs a flow from its Start box along the wires. All boxes wired to the same output run at the same time;
    a box that fails stops only its own branch, and the flow reports the first failure at the end.

    A box with several outputs picks one by its result (True → first, False → second, or a port name); a result
    that is a list of its port names fires them one after the other (Repeat), an async generator of port names
    likewise, one round at a time (For each sets its variable between rounds). A join action (Wait for all) runs
    once every wire leading into it has arrived, a first_only one (Wait for any) for the first wire; other boxes run each time a wire arrives.

    Data wires: a field set to ${box.n3} (or ${box.n3.x}, one field) takes box n3's result. If n3 has run wires
    into it, that's its latest result in this run; if it has none, it runs right then, every time a box needs it
    (like a Live value), and only gives its result: its own outputs don't fire. ${box.t1.user} is what trigger t1's
    Start box gave (empty when another Start box started the run), ${box.input.seconds} an input; the older
    ${box.start.user} is the event's data and the inputs together (a field it doesn't have is empty).

    Entries: a box with extra run dots (a Loop's "stop") runs once at a time per flow; a wire into one of those
    dots, in any run of the flow, is passed to the running box (BoxSignals) instead of starting anything. With its
    `alongside` field set to ALONGSIDE every run has its own copy: a wire from a run goes to that run's copy, from a
    run without one to every copy.

    Lines: a box with entry_fields (Choose value, End) has a run dot per numbered field; a wire into one starts the
    box with only that field read (a wire into its normal run dot counts as the first).

    Stop: every run (also a Test run) is a task of its own; stop(flow name) cancels the flow's runs, which then
    raise FlowStopped (his round 63: an endless loop needs a way out without restarting the toolbox). A flow it
    started as a box runs on; stop that one by its own name."""

    def __init__(self, actions: ActionRegistry, variables: VariableStore) -> None:
        self._actions = actions
        self._variables = variables
        self._last: dict[tuple[str, str], Any] = {}  # (flow, box) → its latest result in any run or test
        self._held: dict[tuple[str, str], Any] = {}  # (flow, box) → a `holds` box's value (Temp variable)
        self.gate = FlowGate(self._stretchable)  # a flow started again while it runs: alongside, in line or skipped
        self._running: dict[tuple[str, str], list[tuple[FlowRun, BoxSignals]]] = {}  # (flow, box) → its copies
        self._runs: dict[asyncio.Task, FlowRun] = {}  # the runs going on now (stop)
        # folder → switched off (FlowLibrary sets it: its FlowFolders); none of that folder's flows starts
        self.folder_off: Callable[[str], bool] = lambda folder: False
        # (flow name, {output: value}) each time a run (not a Test of one box) gives back a value: Live buttons
        # follow them (DeckStates)
        self.outputs_heard: list[Callable[[str, dict[str, Any]], None]] = []

    async def run(self, flow: Flow, event: dict[str, Any] | None = None,
                  inputs: dict[str, Any] | None = None, start: str = START) -> list[dict[str, Any]]:
        """Runs it to the end from the Start box `start` (a trigger's id; Manual by default); the result of every
        box that ran. Raises FlowSkipped if it's switched off, or set to skip and already running. A start that
        stretched a running wait doesn't run: one "stretched" result."""
        self._check_on(flow)
        if self.gate.stretch(flow):
            return [dict(STRETCHED)]
        async with self.gate.enter(flow):
            return (await self._run(flow, event, inputs, start=start)).results

    async def test_run(self, flow: Flow, inputs: dict[str, Any] | None = None,
                       event: dict[str, Any] | None = None, start_at: str | None = None,
                       start: str = START) -> tuple[list[dict[str, Any]], Exception | None]:
        """The editor's Test run: runs it and gives back what every box gave (also the ones run for a data wire)
        and the first failure, instead of raising. event: what a trigger would give (its Start box's values),
        start: which Start box it starts at. start_at: a box id: "Test run from here", that box and what is wired
        after it run; a value from a box before it is what that box gave last time (like Test box)."""
        if start == START:  # `from` on the Manual Start box
            event = {FROM: FROM_TEST, ID: "", **(event or {})}
        try:
            return (await self._run(flow, event, inputs, start_at=start_at, start=start)).results, None
        except FlowStepError as e:
            return e.results, e
        except Exception as e:  # not a box failing: still show it instead of losing it
            return [], e

    async def _run(self, flow: Flow, event: dict[str, Any] | None, inputs: dict[str, Any] | None,
                   ended: asyncio.Future | None = None, start_at: str | None = None, start: str = START) -> FlowRun:
        defaults = _defaults(flow)
        if start == START:
            event = {**_came_from(), **(event or {})}
        run = FlowRun(flow, event or {}, {**defaults, **(inputs or {})}, test=start_at is not None, ended=ended,
                      start=start)
        task = asyncio.create_task(self._go(run, start_at))
        self._runs[task] = run
        try:
            await task
        except asyncio.CancelledError:
            if not run.stopped:  # cancelled from outside (the toolbox closing): not ours to turn into an error
                raise
            raise FlowStopped(f"flow {flow.label!r} was stopped") from None
        finally:
            self._runs.pop(task, None)
        if run.error is not None:
            if isinstance(run.error, FlowStepError):
                run.error.results = run.results  # what ran before (and beside) the failure, for Test run
            raise run.error
        return run

    def running(self, flow_name: str | None = None) -> int:
        """How many runs of the flow go on now (None: of every flow)."""
        return sum(1 for run in self._runs.values() if flow_name is None or run.flow.name == flow_name)

    def stop(self, flow_name: str | None = None) -> int:
        """Stops the runs of the flow (None: of every flow) where they are; how many were stopped."""
        stopped = 0
        for task, run in list(self._runs.items()):
            if (flow_name is None or run.flow.name == flow_name) and not task.done():
                run.stopped = True
                task.cancel()
                stopped += 1
        return stopped

    async def _go(self, run: FlowRun, start_at: str | None) -> None:
        flow, start = run.flow, run.start
        if start_at is None:
            self._last[(flow.name, start)] = dict(run.event)  # its Last start (Manual: from, id), the
            self._last[(flow.name, INPUT)] = dict(run.inputs)                          # kinds of its dots
            await self._follow(run, start, "out")
        else:
            node = flow.node(start_at)
            if node is None:
                raise KeyError(f"box {start_at} isn't in the flow anymore")
            run.arrivals[node.id] = len(flow.wires)  # a "Wait for every wire" started here doesn't wait for the others
            await self._node(run, node)

    async def run_node(self, flow: Flow, node: FlowNode) -> Any:
        """Runs one box on its own (the editor's Test button); input placeholders get their defaults, data wires
        from boxes that run earlier in the flow use what those gave last time."""
        run = FlowRun(flow, {}, _defaults(flow), test=True)
        result = await self._call(run, node)
        if inspect.isasyncgen(result):  # For each / Loop on its own: just the (first) ports it would fire
            ports = []
            async for item in result:
                ports.append(item[0] if isinstance(item, tuple) else item)
                if len(ports) >= TEST_PORTS:
                    break
            await result.aclose()
            return ports
        self._last[(flow.name, node.id)] = result
        return result

    def last_result(self, flow_name: str, node_id: str) -> tuple[bool, Any]:
        """(True, result) if the box ran (or was tested) since the toolbox started, else (False, None)."""
        key = (flow_name, node_id)
        return key in self._last, self._last.get(key)

    def forget(self, flow: Flow) -> int:
        """Clear debug (his 12-08): the boxes' last results go, so the next run shows only its own. What the Start
        boxes and the Input box got last stays (Test box reads it); a frozen box keeps what it saved. How many
        went."""
        keep = {INPUT, *flow.starts()}
        gone = [key for key in self._last if key[0] == flow.name and key[1].split(SETTINGS)[0] not in keep]
        for key in gone:
            del self._last[key]
        return len(gone)

    def register(self, flow: Flow) -> None:
        """Makes the flow the action flow.<name>; its inputs become the action's parameters. A flow with Flow
        output boxes gives back {name: value} (orange dots on its box in other flows), others every box's result.

        The End box: its box in another flow goes on when it is reached (the rest of this flow runs on by itself),
        with the End box's values. Without an End box the box goes on when the flow is done."""

        outputs = self.outputs_of(flow)

        async def run_flow(**inputs: Any) -> Any:
            self._check_on(flow)
            if self.gate.stretch(flow):
                return {} if outputs else [dict(STRETCHED)]
            ended: asyncio.Future = asyncio.get_running_loop().create_future()

            async def whole() -> FlowRun:
                async with self.gate.enter(flow):
                    return await self._run(flow, None, inputs, ended)

            task = asyncio.create_task(whole())
            await asyncio.wait({task, ended}, return_when=asyncio.FIRST_COMPLETED)
            if ended.done():
                run = ended.result()
                if not task.done():  # the flow runs on by itself; a failure there is only logged
                    task.add_done_callback(_log_failure)
            else:
                run = task.result()  # done without reaching the End box (raises if it failed)
            return dict(run.outputs) if outputs else run.results

        # what the Live page, the SAMMI deck and GET /actions see as its parameters
        kinds = {i.name: KINDS.get(i.kind) for i in flow.inputs if i.kind in KINDS}
        run_flow.__signature__ = inspect.Signature([
            inspect.Parameter(i.name, inspect.Parameter.KEYWORD_ONLY,
                              default=inspect.Parameter.empty if i.default is None else _default(i),
                              annotation=kinds[i.name].annotation if i.name in kinds else inspect.Parameter.empty)
            for i in flow.inputs])
        extras: dict[str, Any] = {}  # an input's kind gives its field the kind's picker (a sound file, a colour)
        for name, kind in kinds.items():
            if kind.extra in ("colors", "times"):  # a tuple of field names
                extras[kind.extra] = (*extras.get(kind.extra, ()), name)
            elif kind.extra:
                extras.setdefault(kind.extra, {})[name] = kind.setting
        self._actions.add(flow.action_name, run_flow, flow.description or f"Runs the flow {flow.label}", flow.label,
                          group=flow.folder or NO_FOLDER, outputs={name: "" for name in outputs},
                          offered=flow.as_box, **extras)  # sorted by his folders in Add box (his round 56)

    async def _follow(self, run: FlowRun, source: str, port: str) -> None:
        starts = [(run.flow.node(t), "") for t in run.flow.targets(source, port)]
        for target, entry in run.flow.entries(source, port):
            node = run.flow.node(target)
            if node is not None and entry in self._lines(node):
                starts.append((node, entry))
            elif node is not None and entry in self._start_dots(node):
                starts.append((node, entry))  # one of its `starts` (Remembered value's set)
            elif node is not None and self._starts_it(run, node, entry):
                starts.append((node, ""))  # a Loop's switch while it doesn't loop: it starts
            else:
                self._signal(run, target, entry)
        await asyncio.gather(*(self._node(run, node, line) for node, line in starts if node is not None))

    def _check_on(self, flow: Flow) -> None:
        """Raises FlowSkipped when the flow, or its folder, is switched off."""
        if not flow.enabled:
            raise FlowSkipped(f"flow {flow.label!r} is switched off (Flows page, or its settings in the "
                              "editor)")
        if self.folder_off(flow.folder):
            raise FlowSkipped(f"flow {flow.label!r} is in the folder {flow.folder!r}, which is switched off "
                              "(Flows page)")

    def outputs_of(self, flow: Flow) -> tuple[str, ...]:
        """What the flow gives back, by name, in box order: the values of the box that ends it (End's lines) and
        the names of the boxes that give back (Flow output; typed names only). The orange dots of its box in other
        flows."""
        names = []
        for node in flow.nodes:
            action = self._actions.get(node.action) if node.action in self._actions else None
            if action and action.ends_flow:
                names += action.lines_named(node.params)
            elif action and action.gives_back:
                names.append(str(node.params.get(action.gives_back, "")).strip())
        return tuple(dict.fromkeys(n for n in names if n and "${" not in n))

    def _stretchable(self, flow: Flow) -> bool:
        """A flow with a switched-on box whose `retrigger` field says what a new start does (Wait: start over /
        add the time): a new start then stretches the running one instead of running."""
        for node in flow.nodes:
            action = self._actions.get(node.action) if node.action in self._actions else None
            mode = node.params.get(action.retrigger) if action and action.retrigger and node.enabled else None
            if mode in ON_RETRIGGER and mode != "nothing":
                return True
        return False

    def _starts_it(self, run: FlowRun, node: FlowNode, entry: str) -> bool:
        """A wire into a toggle dot (Loop's switch) of a box that isn't running starts it; decided here, in one go
        with passing it on, so a box that is about to stop can't be started by the same wire."""
        action = self._actions.get(node.action) if node.action in self._actions else None
        if not action or entry not in action.toggles:
            return False
        copies = self._running.get((run.flow.name, node.id), [])
        return not any(r is run for r, _ in copies) and (not copies or self._alongside(action, node))

    @staticmethod
    def _alongside(action, node: FlowNode) -> bool:
        return action.alongside == ALWAYS or (bool(action.alongside) and node.params.get(action.alongside) == ALONGSIDE)

    def _start_dots(self, node: FlowNode) -> dict[str, tuple[str, ...]]:
        """The extra run dots that start the box and tell it which one it was (`starts`); {} for others."""
        return self._actions.get(node.action).starts if node.action in self._actions else {}

    def _lines(self, node: FlowNode) -> list[str]:
        """The run dots of a box with lines (Choose value's value_1, value_2, ...); [] for others."""
        return self._actions.get(node.action).entry_lines(node.params) if node.action in self._actions else []

    async def _node(self, run: FlowRun, node: FlowNode, line: str = "") -> None:
        run.count += 1
        if run.count > MAX_RUNS:
            run.fail(FlowStepError(run.flow.name, node.id, node.action,
                                   RuntimeError(f"more than {MAX_RUNS} boxes ran: is there a wire loop?")))
            return
        action = self._actions.get(node.action) if node.action in self._actions else None
        ports = (action.ports_for(node.params) if action else ()) or (DONE,)
        if action and action.join:  # "Wait for every wire": goes on only when every wire into it has arrived
            run.arrivals[node.id] = run.arrivals.get(node.id, 0) + 1
            if run.arrivals[node.id] < len({w for w in run.flow.wires if w.target == node.id and not w.entry}):
                return
        if action and action.first_only:  # "Go on at first wire": the first wire goes on, the later ones end here
            if node.id in run.first_in:
                return
            run.first_in.add(node.id)
        if node.frozen is not None:  # frozen: gives what it saved and passes on (its run wires are hidden anyway)
            run.values[node.id] = node.frozen.value
            run.results.append({"box": node.id, "action": node.action, "result": node.frozen.value, "frozen": True})
            await self._follow(run, node.id, ports[0])
            return
        if not node.enabled:
            run.results.append({"box": node.id, "action": node.action, "skipped": True})
            if len(ports) == 1:  # a switched-off box passes on; a switched-off If stops here
                await self._follow(run, node.id, ports[0])
            return
        if action and action.entries:
            copies = self._running.setdefault((run.flow.name, node.id), [])
            if copies and not self._alongside(action, node):
                run.results.append({"box": node.id, "action": node.action, "result": "already running"})
                return
            copy = (run, BoxSignals())
            copies.append(copy)
            copy[1].use()
            try:
                await self._run_box(run, node, ports, line)
            finally:
                copies.remove(copy)
            return
        await self._run_box(run, node, ports, line)

    async def _run_box(self, run: FlowRun, node: FlowNode, ports: tuple[str, ...], line: str = "") -> None:
        try:
            result = await self._call(run, node, line)
        except Exception as e:
            run.fail(FlowStepError(run.flow.name, node.id, node.action, e))
            return
        if inspect.isasyncgen(result):  # For each: sets its variable, then hands over one port per round
            run.results.append({"box": node.id, "action": node.action, "result": None})
            self._remember(run, node, None)
            overlapping = self._next_wired(run, node)
            rounds: list[asyncio.Task] = []
            try:
                async for port in result:
                    if isinstance(port, tuple):  # (port, value): the box's value for this round (a Loop's round)
                        port, value = port
                        self._remember(run, node, value)
                    before = run.count
                    self._new_round(run, node.id, port)
                    if overlapping is not None and port == ports[0]:
                        rounds.append(await self._round_alongside(run, node.id, port, overlapping))
                        run.count = before
                        continue
                    await self._follow(run, node.id, port)
                    run.count = before  # rounds don't add up: a Loop may go on for hours
                    if len(run.results) > KEEP_RESULTS:
                        del run.results[:-KEEP_RESULTS // 2]
            except Exception as e:
                run.fail(FlowStepError(run.flow.name, node.id, node.action, e))
            await asyncio.gather(*rounds, return_exceptions=True)  # the run is over when its last round is
            return
        run.results.append({"box": node.id, "action": node.action, "result": result})
        self._remember(run, node, result)
        action = self._actions.get(node.action) if node.action in self._actions else None
        if action and action.writes_back:
            self._write_back(run, node.params.get(action.writes_back), result)
        given: dict[str, Any] = {}
        if action and action.gives_back:  # a Flow output box: given back under the name in that field
            given[str(await self._fill(node.params.get(action.gives_back, ""), run, {})).strip()] = result
        if action and action.ends_flow and isinstance(result, dict):
            given.update(result)  # its values: orange dots of the flow's box in the other flow
        run.outputs.update(given)
        if given and not run.test:
            for heard in self.outputs_heard:
                heard(run.flow.name, given)
        if action and action.ends_flow:
            if run.ended is not None and not run.ended.done():
                run.ended.set_result(run)  # its box in the other flow goes on now
        if len(ports) > 1 and isinstance(result, list) and all(p in ports for p in result):
            for port in result:  # e.g. Repeat 3: each, each, each, done; one after the other
                self._new_round(run, node.id, port)
                await self._follow(run, node.id, port)
            return
        port = ports[0] if len(ports) == 1 else _port(ports, result)
        await self._follow(run, node.id, port)

    @staticmethod
    def _new_round(run: FlowRun, source: str, port: str) -> None:
        """A loop's next round: the Wait for any boxes after this port may let one wire through again."""
        if not run.first_in:
            return
        ahead, todo = set(), [w.target for w in run.flow.wires if w.source == source and w.port == port]
        while todo:
            box = todo.pop()
            if box not in ahead:
                ahead.add(box)
                todo += [w.target for w in run.flow.wires if w.source == box]
        run.first_in -= ahead

    def _signal(self, run: FlowRun, node_id: str, entry: str) -> None:
        """A wire into a box's extra run dot: hands it to that box if it runs (in this or another run)."""
        node = run.flow.node(node_id)
        copies = self._running.get((run.flow.name, node_id), [])
        targets = [s for r, s in copies if r is run] or [s for _, s in copies]  # its own copy, else every one
        for signals in targets:
            signals.send(entry)
        run.results.append({"box": node_id, "action": node.action if node else "",
                            "result": f"{entry}: passed on" if targets else f"{entry}: it wasn't running"})

    async def _call(self, run: FlowRun, node: FlowNode, line: str = "") -> Any:
        """line: the run dot a box with lines was started at; only that field is read (else the first)."""
        pulled: dict[str, Any] = {}  # boxes this box's data wires ran, so two fields from one box run it once
        params = {}
        action = self._actions.get(node.action) if node.action in self._actions else None
        typed, lines = (action.typed, action.value_lines) if action else ((), "")
        typed = (*typed, *action.lines_named(node.params)) if action else typed  # End's values
        entry_lines = self._lines(node)
        if entry_lines:  # only the line that ran it, under the plain name; the others may not have run at all
            arrived = node.params.get(line if line in entry_lines else entry_lines[0], "")
            if arrived == WIRE_IN:
                raise ValueError(f"{line or entry_lines[0]}: no wire leads into it yet (or choose Value for it)")
            fill = self._typed if action.entry_fields in typed else self._fill
            params[action.entry_fields] = await fill(arrived, run, pulled)
        skip = {*entry_lines, count_field(action.entry_fields)} if entry_lines else set()
        if lines:
            skip.add(line_kinds(lines))
        dot = line if action and line in action.starts else ""
        if action and action.starts:  # a field only another start dot reads isn't read (or pulled) here
            skip |= action.start_only(dot)
        for key, value in node.params.items():
            if key in skip:
                continue
            if value == WIRE_IN:
                raise ValueError(f"{key}: no wire leads into it yet (or choose Value for it)")
            if key == lines and isinstance(value, dict):  # a Value box's lines: each one like a typed field
                kinds = node.params.get(line_kinds(lines)) or {}
                params[key] = {name: await self._line(line, kinds.get(name, ""), run, pulled)
                               for name, line in value.items()}
            elif key in typed:
                params[key] = await self._typed(value, run, pulled)
            else:
                params[key] = await self._fill(value, run, pulled)
        if node.gives_settings:
            self._keep(run, node.id + SETTINGS, _settings_of(action, params))
        token, dot_token = current_box.set((run.flow.name, node.id)), started_at.set(dot)
        try:
            result = await self._actions.run(node.action, **params)
        finally:
            started_at.reset(dot_token)
            current_box.reset(token)
        if node.save_as and not inspect.isasyncgen(result):
            self._variables.set(node.save_as, result)
            keep_in_group(self._variables, node.save_as, node.save_group)  # "No group": out of its group
        return result

    async def _typed(self, value: Any, run: FlowRun, pulled: dict[str, Any]) -> Any:
        """A field that takes any kind: typed by hand it is read for what it holds (0.5 is a number); a wire or a
        ${...} in it keeps the kind it brings."""
        if isinstance(value, str) and not PLACEHOLDER.search(value):
            return understand(value)
        return await self._fill(value, run, pulled)

    async def _line(self, value: Any, kind: str, run: FlowRun, pulled: dict[str, Any]) -> Any:
        """A Value box's line: with a kind it is that kind ("007" as Text stays text, "5" as Number is 5, and a
        value that doesn't fit stops the box); without one it is read for what it holds, like a typed field."""
        if kind not in KINDS:
            return await self._typed(value, run, pulled)
        filled = await self._fill(value, run, pulled)
        return filled if kind == "text" else KINDS.get(kind).sent(filled)

    async def _fill(self, value: Any, run: FlowRun, pulled: dict[str, Any]) -> Any:
        if not isinstance(value, str):
            return value
        whole = PLACEHOLDER.fullmatch(value)
        if whole:  # keep the value's type ("${var.pos}" → the position object, "${event.amount}" → 5)
            return await self._value(whole.group(1), whole.group(2), run, pulled)
        parts, last = [], 0
        for match in PLACEHOLDER.finditer(value):
            found = await self._value(match.group(1), match.group(2), run, pulled)
            parts += [value[last:match.start()], str(found)]
            last = match.end()
        return "".join(parts) + value[last:]

    async def _value(self, kind: str, path: str, run: FlowRun, pulled: dict[str, Any]) -> Any:
        if kind == "var":
            return self._variables.lookup(path)
        if kind == "get":  # a Live value: "vts.get_model" or "vts.get_model_position.x", read right now
            category, name, *fields = path.split(".")
            return field_of(await self._actions.run(f"{category}.{name}"), ".".join(fields), f"{category}.{name}")
        if kind == "box":  # a data wire: "n3" (its result) or "n3.x" (one field of it)
            node_id, _, fields = path.partition(".")
            started = self._started(run, node_id)
            if started is not None:  # a Start box (what its trigger gave) or the Input box
                first, _, rest = fields.partition(".")
                return field_of(started.get(first, ""), rest, first) if first else started
            if node_id not in pulled:
                pulled[node_id] = await self._box_result(run, node_id)
            first, _, rest = fields.partition(".")
            if first == SETTINGS:
                return field_of(self._settings(run, node_id), rest, f"box {node_id}'s settings")
            return field_of(pulled[node_id], fields, f"box {node_id}")
        source = run.event if kind == "event" else run.inputs
        return source.get(path, "")

    def _started(self, run: FlowRun, node_id: str) -> dict[str, Any] | None:
        """The values of a Start box or the Input box in this run; None for other boxes. A trigger's Start box that
        didn't start this run gives nothing (each Start box on its own, his round 63). In a test (Test box) it gives
        what it gave last time: his 12-08 Test box on a box after "!load" read the variable "vts_chat_state" instead
        of "vts_chat_state_this", because the command's args were empty."""
        if node_id == INPUT:
            return run.inputs
        if node_id == START:  # files from before round 63 read event and inputs here; from, id
            event = run.event or (self._last.get((run.flow.name, START)) or {} if run.test else {})
            return {**event, **run.inputs}
        if run.flow.trigger(node_id) is not None:
            if node_id == run.start:
                return run.event
            last = self._last.get((run.flow.name, node_id)) if run.test else None
            return dict(last) if isinstance(last, dict) else {}
        return None

    async def _box_result(self, run: FlowRun, node_id: str) -> Any:
        node = run.flow.node(node_id)
        if node is None:
            raise KeyError(f"box {node_id} isn't in the flow anymore")
        if node.frozen is not None:  # frozen: what it saved, it doesn't run (his idea of 10-29)
            return node.frozen.value
        action = self._actions.get(node.action) if node.action in self._actions else None
        if action and action.keeps and node_id in run.values:  # Create object: made once, then kept (his 12-01)
            return run.values[node_id]
        starts = ["", *(action.starts_at(node.params) if action else ())]  # the run dots that start it
        if any(w.target == node_id and w.entry in starts for w in run.flow.wires):  # it runs in the flow: what it gave
            mine = _ROUND.get()
            if mine is not None and node_id in mine:  # a round running alongside the next: its own value
                return mine[node_id]
            if node_id in run.values:
                return run.values[node_id]
            if action and action.holds:  # Temp variable: what it got last, also in an earlier run
                return self._held.get((run.flow.name, node_id), "")
            known, last = self.last_result(run.flow.name, node_id)
            if run.test and known:
                return last
            raise RuntimeError(f"box {node_id} hasn't run yet: wire it to run before this box, or take away the "
                               "wires into it so it runs whenever its value is needed")
        if not node.enabled:
            raise RuntimeError(f"box {node_id} is switched off, so it gives no value")
        if node_id in run.pulling:
            raise RuntimeError(f"box {node_id} needs its own value (the data wires go round in a loop)")
        run.count += 1
        if run.count > MAX_RUNS:
            raise RuntimeError(f"more than {MAX_RUNS} boxes ran: is there a wire loop?")
        run.pulling.add(node_id)
        try:
            result = await self._call(run, node)
        finally:
            run.pulling.discard(node_id)
        if inspect.isasyncgen(result):  # For each gives no value
            await result.aclose()
            result = None
        run.results.append({"box": node.id, "action": node.action, "result": result, "for_wire": True})
        self._remember(run, node, result)
        return result

    def _next_wired(self, run: FlowRun, node: FlowNode) -> BoxSignals | None:
        """A looping box with a wire into its next dot: its BoxSignals (the rounds then run alongside), else None."""
        action = self._actions.get(node.action) if node.action in self._actions else None
        if not action or NEXT not in action.entries:
            return None
        if not any(w.target == node.id and w.entry == NEXT for w in run.flow.wires):
            return None
        return BoxSignals.current()

    async def _round_alongside(self, run: FlowRun, node_id: str, port: str, signals: BoxSignals) -> asyncio.Task:
        """Starts one round on its own, with its own copy of the box values (his round 81: a round can still wait
        and hide things while the next one runs), and comes back when a wire reaches the next dot, or when the
        round is over without one (so a round that never gets there can't hold the loop forever)."""
        signals.take(NEXT)
        values = {**run.values, **(_ROUND.get() or {})}

        async def one_round() -> None:
            _ROUND.set(values)
            await self._follow(run, node_id, port)

        task = asyncio.create_task(one_round())
        while not signals.take(NEXT) and not task.done():
            await signals.wait_for(0.25, NEXT)
        return task

    def _write_back(self, run: FlowRun, field: Any, result: Any) -> None:
        """Set in object (or Insert into list, Remove at position) run on a wire (his 12-01, 12-07): its object or
        list read whole from a keeping box (Create object, Create list)
        becomes the result, for the rest of this run. The kept dict is changed in place, so a round running
        alongside sees it too."""
        found = re.fullmatch(r"\$\{box\.([^.}]+)\}", str(field or "").strip())
        target = run.flow.node(found.group(1)) if found else None
        action = self._actions.get(target.action) if target and target.action in self._actions else None
        if not action or not action.keeps:
            return
        kept = run.values.get(target.id)
        if isinstance(kept, dict) and isinstance(result, dict):
            kept.clear()
            kept.update(result)
        elif isinstance(kept, list) and isinstance(result, list):  # Create list (his 12-07), changed in place too
            kept[:] = result
        else:
            self._remember(run, target, result)

    def _remember(self, run: FlowRun, node: FlowNode, result: Any) -> None:
        self._keep(run, node.id, result)
        action = self._actions.get(node.action) if node.action in self._actions else None
        if action and action.holds:
            self._held[(run.flow.name, node.id)] = result

    def _keep(self, run: FlowRun, key: str, value: Any) -> None:
        """A box's result (key = its id) or its settings (id + SETTINGS), for the data wires of this run (and this
        round), and as its last one for a Test box."""
        run.values[key] = value
        mine = _ROUND.get()
        if mine is not None:
            mine[key] = value
        self._last[(run.flow.name, key)] = value

    def _settings(self, run: FlowRun, node_id: str) -> dict[str, Any]:
        """What box node_id ran with in this run (its `settings` dot); a test run may use the last known."""
        node = run.flow.node(node_id)
        if node is None or not node.gives_settings:
            raise KeyError(f"box {node_id} gives no settings: switch on \"Give its settings\" in its window")
        key = node_id + SETTINGS
        mine = _ROUND.get()
        if mine is not None and key in mine:
            return mine[key]
        if key in run.values:
            return run.values[key]
        known, last = self.last_result(run.flow.name, key)
        if run.test and known:
            return last
        raise RuntimeError(f"box {node_id} hasn't run yet, so it has no settings to give")


def _settings_of(action: Any, params: dict[str, Any]) -> dict[str, Any]:
    """Every field of the box, as it ran: the filled-in values, a field left empty with its default, in the
    box's own order (his 12-08: "every input that can be set")."""
    handler = getattr(action, "handler", None)
    fields = {}
    if handler is not None:
        for p in inspect.signature(handler).parameters.values():
            if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY) and p.default is not p.empty:
                fields[p.name] = p.default
    return {**fields, **params}


def _log_failure(task: asyncio.Task) -> None:
    if not task.cancelled() and task.exception():
        log.warning("a flow ran on after its End box and failed: %s", task.exception())


def _port(ports: tuple[str, ...], result: Any) -> str:
    if isinstance(result, str) and result in ports:
        return result
    return ports[0] if result else ports[1]


def _came_from() -> dict[str, str]:
    """What started a run at the Manual Start box: another flow (a box of it is running right now; the button that
    started that one stays), else what the caller set (a Live button, the API, MCP; the toolbox by default)."""
    came, came_id = started_by.get()
    return {FROM: FROM_FLOW if current_box.get() is not None else came, ID: came_id}


def _defaults(flow: Flow) -> dict[str, Any]:
    """The flow's inputs that have a default, each as its kind (an input left out of a run gets it)."""
    return {i.name: _default(i) for i in flow.inputs if i.default is not None}


def _default(flow_input: FlowInput) -> Any:
    """An input's default as its kind: it is kept as text, so a Yes / no input's "true" would reach a box as
    the text "true" (his 12-21: the plug strip got "on": "true" until the switch was flipped by hand). A default
    that doesn't fit its kind stays as typed."""
    if flow_input.kind in KINDS and flow_input.kind != "text":
        try:
            return KINDS.get(flow_input.kind).sent(flow_input.default)
        except ValueError:
            return flow_input.default
    return flow_input.default
