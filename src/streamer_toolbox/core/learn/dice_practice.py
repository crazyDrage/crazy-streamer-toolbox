import re
from dataclasses import replace

from streamer_toolbox.core.data.box_value import to_number
from streamer_toolbox.core.flows.box_wire import box_source
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_wire import START
from streamer_toolbox.core.flows.start_boxes import END_ID, new_flow
from streamer_toolbox.core.learn.practice_state import PracticeState
from streamer_toolbox.core.learn.practice_step import PracticeStep

NAME = "practice_dice"  # the flow the practice is about: the editor shows the steps while it is open
LABEL = "Practice: roll a dice"
FOLDER = "Practice"
RANDOM, MESSAGE, BUILD = "logic.random", "popup.message", "text.build"
BOXES = (RANDOM, MESSAGE, BUILD)
NAMES = re.compile(r"\{(\w+)\}")


def new_practice_flow() -> Flow:
    """The flow the practice starts from: only Start (no End: a new box then lands right next to Start, not
    a column further, off the canvas on a laptop), switched off (nothing outside the toolbox runs it), in the
    folder Practice."""
    return replace(new_flow(NAME, LABEL, folder=FOLDER, enabled=False,
                            description="The practice of Learn → Practice: roll a dice. Yours to change or "
                                        "delete."), nodes=(), wires=())


def _box(flow: Flow | None, action: str) -> FlowNode | None:
    return next((n for n in flow.nodes if n.action == action), None) if flow else None


def _wired(flow: Flow, source: FlowNode | str | None, target: FlowNode | str | None) -> bool:
    ids = [b.id if isinstance(b, FlowNode) else b for b in (source, target)]
    return None not in ids and any((w.source, w.target) == tuple(ids) for w in flow.wires)


def _from(node: FlowNode | None, key: str, source: FlowNode | None) -> bool:
    """`key` of `node` takes `source`'s value over a value wire."""
    wire = box_source(node.params.get(key)) if node and source else None
    return wire is not None and wire[0] == source.id


def _names(build: FlowNode | None) -> list[str]:
    return NAMES.findall(str(build.params.get("text", ""))) if build else []


def _random_set(flow: Flow | None) -> bool:
    box = _box(flow, RANDOM)
    return box is not None and (to_number(box.params.get("lowest", 1)),
                                to_number(box.params.get("highest", 100))) == (1, 6)


def _text_built(flow: Flow | None) -> bool:
    build, random = _box(flow, BUILD), _box(flow, RANDOM)
    return any(_from(build, name, random) for name in _names(build))


def _shown(flow: Flow | None) -> bool:
    return _from(_box(flow, MESSAGE), "message", _box(flow, BUILD))


def _built(flow: Flow | None) -> bool:
    """Everything up to the Test run, in this flow."""
    return flow is not None and _random_set(flow) and _wired(flow, START, _box(flow, RANDOM)) and \
        _wired(flow, _box(flow, RANDOM), _box(flow, MESSAGE)) and _text_built(flow) and _shown(flow)


def _straight_to_end(state: PracticeState) -> str:
    if _wired(state.flow, START, END_ID):
        return ("Start is still wired straight to End as well, so End may stop the flow before the dice is "
                "rolled. Click that wire and press Delete.")
    return ""


def _random_order(state: PracticeState) -> str:
    box = _box(state.flow, RANDOM)
    low, high = (to_number(box.params.get(k, d)) for k, d in (("lowest", 1), ("highest", 100))) if box else (1, 1)
    if low is not None and high is not None and low > high:
        return "From is bigger than To: From is the lowest number, To the highest."
    return ""


def _message_unwired(state: PracticeState) -> str:
    if _box(state.flow, MESSAGE) and not _wired(state.flow, _box(state.flow, RANDOM), _box(state.flow, MESSAGE)):
        return ("Show message is there, but no run wire goes into it yet: drag from Random number's round dot on "
                "the right to Show message's round dot on the left.")
    return ""


def _name_unwired(state: PracticeState) -> str:
    build = _box(state.flow, BUILD)
    if build is None:
        return ""
    names = _names(build)
    if not names:
        return "The text has no {name} in it yet, e.g. You rolled {number}"
    missing = [n for n in names if n not in build.params]
    if missing:
        return f"The text uses {{{missing[0]}}}: press + Add value on Build text and call it {missing[0]}."
    return ""


def _message_from_elsewhere(state: PracticeState) -> str:
    message = _box(state.flow, MESSAGE)
    if message and str(message.params.get("message", "")).strip() and not _shown(state.flow):
        return ("Message has a typed text or another box in it: take that out and wire Build text's square "
                "dot into it instead.")
    return ""


def dice_steps() -> list[PracticeStep]:
    """Roll a dice: a flow that shows "You rolled 4" in the toolbox. Nothing in it needs a program, an account
    or a stream, so it is safe to try anything."""
    return [
        PracticeStep(
            "Add a Random number box",
            "Press **Add box** (top of the Box panel, left of the boxes; or right-click an empty spot of the "
            "canvas → **Add box here**), type **Random number** and pick it. The box appears next to Start, and "
            "its settings open in the Box panel.",
            lambda s: _box(s.flow, RANDOM) is not None),
        PracticeStep(
            "Make it a dice: From 1, To 6",
            "In the Box panel (click the Random number box if it is closed), type `6` into **To**. **From** "
            "already is 1: a grey *default* is what a field takes when you leave it empty.",
            lambda s: _random_set(s.flow), _random_order),
        PracticeStep(
            "Run wire: Start → Random number",
            "Boxes run along **run wires** (round dots, solid line). Drag from the **round dot on the right of "
            "Start** to the **round dot on the left of Random number**. Now pressing Start rolls the dice.",
            lambda s: _wired(s.flow, START, _box(s.flow, RANDOM)), _straight_to_end),
        PracticeStep(
            "Show message, after the dice",
            "Add a **Show message** box (Popups) and draw a run wire from **Random number** to it. Show message "
            "puts a window on the toolbox screen.",
            lambda s: _wired(s.flow, _box(s.flow, RANDOM), _box(s.flow, MESSAGE)), _message_unwired),
        PracticeStep(
            "Build the text with the number",
            "Add a **Build text** box. Type `You rolled {number}` as its text and press **+ Add value**, named "
            "`number`. Then drag from the **square dot of Random number** (its value) to the square dot of "
            "**number**. That orange dotted line is a **value wire**: it hands a value over, it doesn't decide "
            "when anything runs.",
            lambda s: _text_built(s.flow), _name_unwired),
        PracticeStep(
            "Hand the text to Show message",
            "Drag from the **square dot of Build text** to the square dot of Show message's **Message** field.",
            lambda s: _shown(s.flow), _message_from_elsewhere),
        PracticeStep(
            "Test run",
            "Press **Test run**, then **Run it**. A window says what you rolled, and each box shows what it "
            "gave. Run it a few times: the number changes.",
            lambda s: _built(s.flow) and bool(s.ran) and {_box(s.flow, RANDOM).id,
                                                         _box(s.flow, MESSAGE).id} <= s.ran),
        PracticeStep(
            "Save",
            "Press **Save**. The flow is switched off, so only Test run and its own Start button start it.",
            lambda s: _built(s.saved)),
    ]


DONE = ("**Done: that is a whole flow.** Ideas to try next, the steps don't check them:\n\n"
        "- An **If** box after Random number: Value ← the dice, Check `>=`, Compare with `4`. Two Show messages: "
        "'then' says you win, 'else' says try again.\n"
        "- Give it a trigger: **Add trigger** → Chat command `!dice`, and **Send chat message** instead of Show "
        "message (needs Twitch connected and the flow switched on).\n"
        "- Put it on a Live button: Live → edit → add a button for this flow.")
