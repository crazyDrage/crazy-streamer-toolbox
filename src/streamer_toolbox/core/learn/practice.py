from collections.abc import Callable
from dataclasses import dataclass

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.learn.practice_step import PracticeStep


@dataclass(frozen=True)
class Practice:
    """A guided practice of the Learn tab: Learn makes its flow (new_flow, named `name`); while that flow is
    open in the editor, the editor shows `steps` and ticks each one off as it gets built; `done` is said at
    the end (Markdown)."""

    name: str
    title: str
    new_flow: Callable[[], Flow]
    steps: Callable[[], list[PracticeStep]]
    done: str
    boxes: frozenset[str] = frozenset()  # Add box shows them in its flow even when they aren't tested yet
