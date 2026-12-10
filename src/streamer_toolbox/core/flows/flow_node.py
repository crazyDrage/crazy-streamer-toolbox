from dataclasses import dataclass, field
from typing import Any

from streamer_toolbox.core.flows.frozen_box import FrozenBox


@dataclass(frozen=True)
class FlowNode:
    """One box in a flow: run `action` with `params`.

    Text in params may use ${var.name} / ${var.name.field} (variables), ${input.name} (the flow's inputs) and
    ${event.key} (what triggered it); a value that is only a placeholder keeps its type (a position stays an
    object). `save_as` stores what the action returns in that variable (into the group `save_group`, his 12-07,
    when given). A switched-off box is skipped, but the
    boxes after it still run. `gives_settings` (his 12-08): one more orange dot, `settings`, with what the box
    ran with (every field, filled in), so it can be saved and given to the next box (${box.n3.@settings}). `box` is where it sits in the box view (x, y). `outputs` = data dots of this one box
    ({key: kind}), from its last result (his round 60: per box, not a new box) or what's wired into it.
    """

    id: str
    action: str
    params: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    note: str = ""
    save_as: str = ""
    box: tuple[float, float] | None = None
    outputs: dict[str, str] = field(default_factory=dict)
    frozen: FrozenBox | None = None  # frozen: gives the value it saved, doesn't run in the flow (FrozenBox)
    save_group: str = ""  # the group save_as's variable goes into ("" = it stays where it is)
    gives_settings: bool = False  # the `settings` dot: what the box ran with
