from abc import ABC, abstractmethod
from typing import Any, Optional

from streamer_toolbox.core.popups.pick_answer import PickAnswer


class ConfirmService(ABC):
    """Asks the streamer something: yes or no (e.g. before an action Kit or a timer wants to run), or which one of
    a list."""

    @abstractmethod
    async def ask(self, question: str, timeout: float = 20.0) -> Optional[bool]:
        """True/False from the first answer, None if nobody answered in time or no GUI is open."""

    @abstractmethod
    async def pick(self, question: str, items: list[Any], timeout: float = 60.0) -> PickAnswer:
        """The first item picked, or that it was cancelled, or that nobody answered in time / no GUI is open."""
