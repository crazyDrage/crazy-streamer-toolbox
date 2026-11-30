from abc import ABC, abstractmethod
from typing import Any


class BoxNames(ABC):
    """How the editor names boxes, their fields and triggers, for a practice made from a flow (FlowRebuild): the
    steps say "Build text", not "text.build"."""

    @abstractmethod
    def box(self, action: str) -> str:
        """The box's name as Add box lists it."""

    @abstractmethod
    def help(self, action: str) -> str:
        """The box's one line of help (what it does); empty if it has none."""

    @abstractmethod
    def field(self, action: str, key: str) -> str:
        """A field's name as the box form shows it."""

    @abstractmethod
    def default(self, action: str, key: str) -> Any:
        """What the field takes when it is left empty (None: nothing)."""

    @abstractmethod
    def trigger(self, kind: str) -> str:
        """A trigger's name as Add trigger lists it."""
