from dataclasses import replace

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.learn.box_names import BoxNames
from streamer_toolbox.core.learn.flow_parts import SEP, FlowParts
from streamer_toolbox.core.learn.plan_step import PlanStep
from streamer_toolbox.core.learn.practice import Practice
from streamer_toolbox.core.learn.practice_plan import PracticePlan
from streamer_toolbox.core.learn.practice_state import PracticeState
from streamer_toolbox.core.learn.practice_step import PracticeStep

PREFIX = "practice_of_"  # practice_of_<the flow's name> (not practice_: Learn's own practices are called that)
FOLDER = "Practice"
# boxes that need no program, account or stream and change nothing that stays: Test run is safe to ask for
SAFE = {"logic", "text", "popup", "list", "json", "data", "object", "time"}
ADD_BOX = "Press **Add box** and type its name."
TRIGGER_TEXT = ("A **trigger** starts the flow by itself when something happens. Press **Add trigger** and pick "
                "it: it gets a Start box of its own, its orange dots are what happened.")


class FlowRebuild:
    """A practice of a flow (his 11-29: "Can you do that with every flow?"): its plan's steps, each ticked off
    part by part (FlowParts) while the learner builds, then Test run (when the plan says so) and Save.

    A plan is made from the flow alone (made_from: box by box in the order it runs, each with the box's help)
    or crafted by hand (his 11-29: "an option to craft it manually"): its steps edited, or recorded while the
    flow is built (record: what is new since the last step becomes the next step)."""

    def __init__(self, name: str, plan: PracticePlan, names: BoxNames) -> None:
        self._name = name
        self._plan = plan
        self._names = names
        self._parts = FlowParts(plan.target, names)

    @staticmethod
    def name_for(target_name: str) -> str:
        return PREFIX + target_name

    def practice(self) -> Practice:
        return Practice(self._name, self._plan.target.label, self.new_flow, self.steps, self._done_text(),
                        self._parts.actions())

    def new_flow(self) -> Flow:
        """What the learner starts from: the plan's start (a recording's), else Start and the inputs only;
        switched off, not a box elsewhere."""
        target = self._plan.target
        base = self._plan.start or Flow(target.name, target.label, inputs=target.inputs,
                                        start_box=target.start_box, input_box=target.input_box)
        return replace(base, name=self._name, label=f"Practice: {target.label}", folder=FOLDER, enabled=False,
                       as_box=False, description=f"Practice: build {target.label!r} yourself, step by step. Yours "
                                                 f"to change or delete; the flow itself stays as it is.")

    # --- making a plan

    @staticmethod
    def made_from(target: Flow, names: BoxNames) -> PracticePlan:
        """The plan of a flow alone: a step per trigger and per box, in the order it runs."""
        parts = FlowParts(target, names)
        steps = []
        for owner, keys in parts.groups():
            if keys[0].startswith("trigger" + SEP):
                steps.append(PlanStep(f"Trigger: {parts.trigger_name(owner)}", TRIGGER_TEXT, tuple(keys)))
            else:
                about = parts.help(owner)
                steps.append(PlanStep(parts.name(owner), (f"{about}\n\n" if about else "") + ADD_BOX, tuple(keys)))
        safe = all(n.action.split(".")[0] in SAFE for n in target.nodes)
        return PracticePlan(target, tuple(steps), test_run=safe)

    @staticmethod
    def recording(flow: Flow) -> PracticePlan:
        """A recording begins: the learner starts from the flow as it is now; no steps yet."""
        return PracticePlan(flow, (), start=flow, recording=True)

    @staticmethod
    def new_parts(plan: PracticePlan, flow: Flow, names: BoxNames) -> list[str]:
        """The parts of the flow as it is now that no step has yet and the start didn't have already."""
        parts = FlowParts(flow, names)
        used = {key for step in plan.steps for key in step.parts}
        start = plan.start
        return [key for key in parts.keys()
                if key not in used and not (start is not None and parts.there(key, start))]

    @staticmethod
    def record(plan: PracticePlan, flow: Flow, names: BoxNames, step: PlanStep) -> PracticePlan:
        """The flow as it is now becomes what the practice builds, and what is new in it the next step (step's
        own parts are ignored). Parts of earlier steps that are gone from the flow go from their steps too."""
        new = FlowRebuild.new_parts(plan, flow, names)
        there = set(FlowParts(flow, names).keys())
        steps = tuple(replace(s, parts=tuple(k for k in s.parts if k in there)) for s in plan.steps)
        return replace(plan, target=flow, steps=(*steps, replace(step, parts=tuple(new))))

    # --- the steps

    def steps(self) -> list[PracticeStep]:
        steps = [self._step(step) for step in self._plan.steps]
        if self._plan.test_run:
            steps.append(PracticeStep(
                "Test run",
                "Press **Test run**, then **Run it**. Each box shows what it gave: that is how you see how the "
                "flow works inside.",
                lambda s: self._built(s.flow) and bool(set(self._parts.match(s.flow).values()) & s.ran)))
        steps.append(PracticeStep(
            "Save",
            "Press **Save**. The practice flow is switched off, so nothing starts it by accident.",
            lambda s: s.saved is not None and self._built(s.saved)))
        return steps

    def _step(self, step: PlanStep) -> PracticeStep:
        keys = [k for k in step.parts if self._parts.text(k) is not None]

        def parts(state: PracticeState) -> list[tuple[str, bool]]:
            return [(self._parts.text(k), self._parts.there(k, state.flow)) for k in keys]

        def wrong(state: PracticeState) -> str:
            return step.hint or self._extra(state)

        return PracticeStep(step.title, step.text, lambda s: all(self._parts.there(k, s.flow) for k in keys),
                            wrong, parts)

    def _built(self, flow: Flow) -> bool:
        return all(self._parts.there(k, flow) for step in self._plan.steps for k in step.parts
                   if self._parts.text(k) is not None)

    def _extra(self, state: PracticeState) -> str:
        """A box the flow doesn't have at all: fine to try, but no step needs it."""
        wanted = self._parts.actions()
        extra = next((n for n in state.flow.nodes if n.action not in wanted), None)
        if extra is None:
            return ""
        return (f"{self._names.box(extra.action)} isn't in the flow you are building: fine to try, but no step "
                f"needs it.")

    def _done_text(self) -> str:
        target = self._plan.target
        where = f" in the folder {target.folder}" if target.folder else ""
        more = "" if self._plan.test_run else (" Test run wasn't one of the steps: the flow may use a program or "
                                               "your stream, so try it when you mean it.")
        return (f"**Done: you built {target.label!r} yourself.** The flow itself{where} is unchanged.{more}\n\n"
                f"Try next: change a setting or a wire and see what changes, or delete the practice flow when you "
                f"don't need it any more.")
