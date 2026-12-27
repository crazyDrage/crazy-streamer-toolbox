from typing import Any, Optional

from streamer_toolbox.core.interfaces.confirm_service import ConfirmService
from streamer_toolbox.core.popups.pick_answer import PickAnswer


class FakeConfirmService(ConfirmService):
    """Answers every question with the answer it was given, and remembers what was asked."""

    def __init__(self, answer: Optional[bool] = None, picked: PickAnswer = PickAnswer()) -> None:
        self.answer = answer
        self.picked = picked
        self.asked: list[tuple[str, float]] = []
        self.lists: list[list[Any]] = []

    async def ask(self, question: str, timeout: float = 20.0) -> Optional[bool]:
        self.asked.append((question, timeout))
        return self.answer

    async def pick(self, question: str, items: list[Any], timeout: float = 60.0) -> PickAnswer:
        self.asked.append((question, timeout))
        self.lists.append(items)
        return self.picked
