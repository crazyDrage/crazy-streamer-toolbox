from dataclasses import replace
from pathlib import Path

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.learn.box_names import BoxNames
from streamer_toolbox.core.learn.flow_parts import FlowParts
from streamer_toolbox.core.learn.flow_rebuild import PREFIX, FlowRebuild
from streamer_toolbox.core.learn.plan_step import PlanStep
from streamer_toolbox.core.learn.practice import Practice
from streamer_toolbox.core.learn.practice_plan import PracticePlan
from streamer_toolbox.core.learn.practices import PRACTICES

ENDING = ".practice.toml"


class PracticeBook:
    """Every practice there is: the ones written by hand in code (PRACTICES, Learn → Practice) and one for any
    flow (FlowRebuild, his 11-29: "Can you do that with every flow?"). A flow's practice is kept as a plan
    (folder/practice_of_<flow>.practice.toml): a copy of the flow as it was, so changing or deleting the flow
    later doesn't change the steps halfway, and the steps, made from the flow or crafted by hand (edited, or
    recorded while the flow is built: his 11-29 "edit the flow, save the step, add more parts, save the
    step")."""

    def __init__(self, folder: Path, library: FlowLibrary, names: BoxNames) -> None:
        self._folder = folder
        self._library = library
        self.names = names

    def get(self, name: str) -> Practice | None:
        """The practice whose flow is called name (None: that flow isn't a practice)."""
        if name in PRACTICES:
            return PRACTICES[name]
        plan = self.plan(name)
        return FlowRebuild(name, plan, self.names).practice() if plan is not None else None

    def parts(self, name: str) -> FlowParts | None:
        """What the practice's flow is made of, to show its parts while its steps are edited."""
        plan = self.plan(name)
        return FlowParts(plan.target, self.names) if plan is not None else None

    def plan(self, name: str) -> PracticePlan | None:
        file = self._file(name)
        if not name.startswith(PREFIX) or not file.is_file():
            return None
        try:
            return PracticePlan.from_text(file.read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def save_plan(self, name: str, plan: PracticePlan) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        self._file(name).write_text(plan.to_text(), encoding="utf-8")

    def start(self, flow: Flow) -> str:
        """The practice of a flow: made from the flow (plan kept, empty practice flow saved) unless there is one.
        Gives the practice flow's name, to open."""
        name = FlowRebuild.name_for(flow.name)
        plan = self.plan(name)
        if plan is None:
            plan = FlowRebuild.made_from(flow, self.names)
            self.save_plan(name, plan)
        if self._library.get(name) is None:
            self._library.save(FlowRebuild(name, plan, self.names).new_flow())
        return name

    def again(self, name: str) -> None:
        """Start over: the practice flow as the learner starts it (the plan stays)."""
        practice = self.get(name)
        if practice is not None:
            self._library.save(practice.new_flow(), name)

    # --- recording (his 11-29: "edit the flow, save the step, add more parts, save the step, ...")

    def recording(self, flow_name: str) -> PracticePlan | None:
        """The plan being recorded on this flow, None when none is."""
        plan = self.plan(FlowRebuild.name_for(flow_name))
        return plan if plan is not None and plan.recording else None

    def start_recording(self, flow: Flow) -> None:
        """What the flow is now is where the learner starts; what is added from here on becomes steps. A
        practice the flow had is replaced."""
        self.save_plan(FlowRebuild.name_for(flow.name), FlowRebuild.recording(flow))

    def new_parts(self, flow: Flow) -> list[str]:
        """What the next recorded step would get: what is new in the flow since the last one."""
        plan = self.recording(flow.name)
        return FlowRebuild.new_parts(plan, flow, self.names) if plan is not None else []

    def record_step(self, flow: Flow, step: PlanStep) -> PracticePlan:
        name = FlowRebuild.name_for(flow.name)
        plan = FlowRebuild.record(self.recording(flow.name), flow, self.names, step)
        self.save_plan(name, plan)
        return plan

    def finish_recording(self, flow: Flow, test_run: bool) -> str:
        """The recording is done: the practice flow made new from where the recording began. Gives its name."""
        name = FlowRebuild.name_for(flow.name)
        plan = replace(self.recording(flow.name), recording=False, test_run=test_run)
        self.save_plan(name, plan)
        self._library.save(FlowRebuild(name, plan, self.names).new_flow())
        return name

    def stop_recording(self, flow: Flow) -> None:
        """Recording given up: no practice of the flow is kept."""
        self._file(FlowRebuild.name_for(flow.name)).unlink(missing_ok=True)

    @staticmethod
    def can_practice(flow: Flow) -> bool:
        """Not a practice itself."""
        return flow.name not in PRACTICES and not flow.name.startswith("practice_")

    def _file(self, name: str) -> Path:
        return self._folder / f"{name}{ENDING}"
