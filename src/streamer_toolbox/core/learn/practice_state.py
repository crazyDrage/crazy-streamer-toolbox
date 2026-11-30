from dataclasses import dataclass

from streamer_toolbox.core.flows.flow import Flow


@dataclass(frozen=True)
class PracticeState:
    """What a practice step looks at: the flow as it is in the editor now (not saved yet), the boxes (ids) of
    its last Test run that went through without an error, and the flow as it is saved (None: not yet)."""

    flow: Flow
    ran: frozenset[str] = frozenset()
    saved: Flow | None = None
