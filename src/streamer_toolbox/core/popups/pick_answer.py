from dataclasses import dataclass
from typing import Any

PICKED, CANCELLED, NO_ANSWER = "picked", "cancelled", "no_answer"


@dataclass(frozen=True)
class PickAnswer:
    """What came back from a "pick one of these" popup: how it ended, and the item (only when picked)."""

    way: str = NO_ANSWER
    item: Any = None

    @property
    def picked(self) -> bool:
        return self.way == PICKED
