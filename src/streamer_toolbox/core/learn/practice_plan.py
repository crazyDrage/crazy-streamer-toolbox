import tomllib
from dataclasses import dataclass

import tomlkit

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.learn.plan_step import PlanStep


@dataclass(frozen=True)
class PracticePlan:
    """A practice made from a flow, as it is kept (one file): the flow it builds (`target`), the flow the
    learner starts from (`start`: None = empty, only Start and the inputs; a recorded practice starts from the
    flow as it was when the recording began), the steps, whether Test run is a step at the end, and whether it
    is being recorded right now (his 11-29: "edit the flow, save the step, add more parts, save the step")."""

    target: Flow
    steps: tuple[PlanStep, ...] = ()
    start: Flow | None = None
    test_run: bool = False
    recording: bool = False

    def to_text(self) -> str:
        data: dict = {"test_run": self.test_run, "recording": self.recording,
                      "target": {"name": self.target.name, **FlowStore.to_data(self.target)}}
        if self.start is not None:
            data["start"] = {"name": self.start.name, **FlowStore.to_data(self.start)}
        data["steps"] = [s.to_data() for s in self.steps]
        return tomlkit.dumps(data)

    @classmethod
    def from_text(cls, text: str) -> "PracticePlan":
        data = tomllib.loads(text)
        target, start = data["target"], data.get("start")
        return cls(FlowStore.parse(str(target["name"]), target),
                   tuple(PlanStep.from_data(s) for s in data.get("steps", [])),
                   FlowStore.parse(str(start["name"]), start) if start else None,
                   bool(data.get("test_run", False)), bool(data.get("recording", False)))
