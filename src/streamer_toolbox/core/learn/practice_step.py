from collections.abc import Callable
from dataclasses import dataclass

from streamer_toolbox.core.learn.practice_state import PracticeState

Parts = Callable[[PracticeState], list[tuple[str, bool]]]


@dataclass(frozen=True)
class PracticeStep:
    """One step of a practice (his 11-29: "a tutorial where people can try around and find out, in a guided
    way"): what to do (text, Markdown) and when it is done. `wrong` finds a usual mistake while the step
    is not done yet (a text to show, empty = none). `parts` is the step's to-do list, each with whether it is
    done yet (Markdown, ticked one by one under the text; a practice made from a flow has one per setting and
    wire)."""

    title: str
    text: str
    done: Callable[[PracticeState], bool]
    wrong: Callable[[PracticeState], str] = lambda state: ""
    parts: Parts = lambda state: []
