from dataclasses import replace

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.upgrades.settings_upgrade import SettingsUpgrade

ONE, ALL = "obs.sources_in_scenes", "obs.all_sources_in_scenes"


class AllSourcesUpgrade(SettingsUpgrade):
    """Settings version 14 (2026-12-15, docs/SETTINGS_CHANGES.md), his "`Source` is not possible to remove the
    name after setting one. It is better to split the box into all and one given": Where is a source needs a
    source now, every source is the box Everything in all scenes. A Where is a source box saved with its source
    empty (or without it) becomes Everything in all scenes, same id, so its wires stay and it gives the same
    list."""

    version = 14
    about = "Everything in all scenes"

    def __init__(self, flows: FlowLibrary) -> None:
        self._flows = flows

    def run(self) -> list[str]:
        said = []
        for flow in self._flows.all():
            changed = self.flow(flow)
            if changed != flow:
                self._flows.save(changed, flow.name)
                said.append(f"flow {flow.label!r}: Where is a source without a source is Everything in all scenes")
        return said

    def flow(self, flow: Flow) -> Flow:
        if not any(_every_source(node.action, node.params) for node in flow.nodes):
            return flow
        return replace(flow, nodes=tuple(
            replace(node, action=ALL, params={k: v for k, v in node.params.items() if k != "source"})
            if _every_source(node.action, node.params) else node for node in flow.nodes))


def _every_source(action: str, params: dict) -> bool:
    return action == ONE and not str(params.get("source") or "").strip()
