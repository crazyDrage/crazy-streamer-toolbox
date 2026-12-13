from dataclasses import replace
from typing import Any

from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.widgets.widget_store import WidgetStore


class WidgetRename:
    """Gives a widget a new name: its folder, and every flow box that sends only to it ("Only to: widget
    <old>" becomes "widget <new>"), so the events still reach it. OBS's Browser sources are OverlaySource.move."""

    def __init__(self, store: WidgetStore, flows: FlowLibrary) -> None:
        self._store = store
        self._flows = flows

    def rename(self, old: str, new: str) -> list[str]:
        """Renames it; the labels of the flows that were changed."""
        self._store.rename(old, new)
        table = {f"widget {old}": f"widget {new}"}
        changed = []
        for flow in self._flows.all():
            nodes = tuple(replace(node, params=_swap(node.params, table)) for node in flow.nodes)
            if nodes != flow.nodes:
                self._flows.save(replace(flow, nodes=nodes))
                changed.append(flow.label)
        return changed


def _swap(value: Any, table: dict[str, str]) -> Any:
    if isinstance(value, dict):
        return {k: _swap(v, table) for k, v in value.items()}
    if isinstance(value, list):
        return [_swap(v, table) for v in value]
    if isinstance(value, str):
        return table.get(value, value)
    return value
