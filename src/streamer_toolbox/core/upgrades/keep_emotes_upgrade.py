from dataclasses import replace
from typing import Any

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_wire import DONE, FlowWire
from streamer_toolbox.core.media.emote_loop import emote_loop
from streamer_toolbox.core.upgrades.box_references import free_id
from streamer_toolbox.core.upgrades.settings_upgrade import SettingsUpgrade

KEEP, OLD_BOX = "media.keep_locally", "media.keep_emotes_locally"
DICT = "emoji_dict"
SHARED = ("folder", "max_mb", "file_mb", "days")  # what each Keep media locally of the loop gets


class KeepEmotesUpgrade(SettingsUpgrade):
    """Settings version 12 (2026-12-01, docs/SETTINGS_CHANGES.md), his "`Media · Keep media locally` should not
    have the input `Emoji dictionary`", then (not a box only for Twitch) "The box will be run before the loop, and
    this will create the object. the `Objects · Set in object` box will set the value": an emoji dictionary's
    pictures are kept by a loop (core/media/emote_loop.py): Create object → For each key → Keep media locally →
    Set in object.

    A Keep media locally box with an emoji dictionary and no web address becomes that loop; its id goes to the
    Create object, so the wires into it stay, and ${box.<id>.emoji_dict} reads ${box.<id>}. Its done wires leave
    from the For each's done. One with a web address too keeps it; the loop comes after it on its done wire. A
    Keep emotes locally box (the box this step made at first, on his settings only) becomes the loop the same
    way."""

    version = 12
    about = "emotes kept by a loop"

    def __init__(self, flows: FlowLibrary) -> None:
        self._flows = flows

    def run(self) -> list[str]:
        said = []
        for flow in self._flows.all():
            changed = self.flow(flow)
            if changed != flow:
                self._flows.save(changed, flow.name)
                said.append(f"flow {flow.label!r}: its emoji dictionary kept by a For each loop")
        return said

    def flow(self, flow: Flow) -> Flow:
        old = [node.id for node in flow.nodes
               if node.action == OLD_BOX or (node.action == KEEP and DICT in node.params)]
        for node_id in old:
            flow = _loop(flow, node_id)
        return flow


def _loop(flow: Flow, node_id: str) -> Flow:
    keep = flow.node(node_id)
    taken = {node.id for node in flow.nodes} | {trigger.id for trigger in flow.triggers}
    with_url = keep.action == KEEP and bool(str(keep.params.get("url") or "").strip())
    ids = []
    for _ in range(6 if with_url else 5):
        ids.append(free_id(taken))
        taken.add(ids[-1])
    create = ids.pop(0) if with_url else keep.id
    keys, each, get, kept, put = ids
    x, y = keep.box or (0.0, 0.0)
    nodes, wires = emote_loop((create, keys, each, get, kept, put), keep.params.get(DICT, ""),
                              {k: v for k, v in keep.params.items() if k in SHARED},
                              (x + 300.0, y) if with_url else (x, y))
    changed = []
    for node in flow.nodes:
        if node.id != keep.id:
            changed.append(node)
            continue
        if with_url:
            changed.append(replace(keep, params={k: v for k, v in keep.params.items() if k != DICT}))
        changed.extend(nodes)
    changed = [replace(node, params=_dict_at(node.params, keep.id, create)) for node in changed]
    after = [wire for wire in flow.wires if wire.source == keep.id and wire.port == DONE]
    kept_wires = [wire for wire in flow.wires if wire not in after]
    if with_url:
        kept_wires.append(FlowWire(keep.id, DONE, create))
    moved = [replace(wire, source=each) for wire in after]
    return replace(flow, nodes=tuple(changed), wires=tuple(kept_wires) + wires + tuple(moved))


def _dict_at(value: Any, old: str, new: str) -> Any:
    """`value` with ${box.old.emoji_dict...} reading box `new` (the Create object)."""
    if isinstance(value, str):
        return value.replace(f"${{box.{old}.{DICT}", f"${{box.{new}")
    if isinstance(value, dict):
        return {key: _dict_at(item, old, new) for key, item in value.items()}
    if isinstance(value, list):
        return [_dict_at(item, old, new) for item in value]
    return value
