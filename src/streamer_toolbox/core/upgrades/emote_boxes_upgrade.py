from dataclasses import replace
from typing import Any

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_wire import DONE, FlowWire
from streamer_toolbox.core.upgrades.box_references import free_id, point_at
from streamer_toolbox.core.upgrades.settings_upgrade import SettingsUpgrade

TWITCH, BTTV = "twitch.emotes", "twitch.bttv_emotes"
KEEP, REMEMBER, LIST = "media.keep_locally", "cache.value", "twitch.bttv_emote_list"
FOLDERS = {TWITCH: "twitch_emotes", BTTV: "bttv_emotes"}  # what the Folder field was by default: the files stay
LIMITS = {"max_mb": 100, "file_mb": 5, "days": 30}  # what the emote boxes kept their pictures with
LIST_GROUP, LIST_MINUTES = "bttv_emote_list", "360"  # BetterTTV was asked once in 6 hours
STEP, BELOW = 300.0, 260.0  # where the new boxes go in the box view
NEEDS_LIST = "Needs a BetterTTV emote list: wire one into Emotes"


class EmoteBoxesUpgrade(SettingsUpgrade):
    """Settings version 9 (2026-11-23, docs/SETTINGS_CHANGES.md), his "the keep media localy should be a seperate
    box" (11-14) and "We shoudl seperate the chache for twitch and BetterTTV emotes" (11-23). Twitch emotes and
    BetterTTV emotes lose Keep on this PC and Folder: a Keep media locally box after each does that, in the same
    folder, so nothing is downloaded again. What read their dictionary reads the Keep box's.

    BetterTTV emotes no longer asks BetterTTV: Remembered value (6 hours) → BetterTTV emote list → (set) comes in
    front of it. A box that no run wire reaches, or that is off or frozen, can't get that chain: it gets a note."""

    version = 9
    about = "emotes through Keep media locally"

    def __init__(self, flows: FlowLibrary) -> None:
        self._flows = flows

    def run(self) -> list[str]:
        said = []
        for flow in self._flows.all():
            changed = self.flow(flow)
            if changed != flow:
                self._flows.save(changed, flow.name)
                said.append(f"flow {flow.label!r}: emotes kept by a Keep media locally box")
        return said

    def flow(self, flow: Flow) -> Flow:
        old = [node.id for node in flow.nodes if node.action in FOLDERS and _old_shape(node, flow)]
        if not old:
            return flow
        nodes, wires = list(flow.nodes), list(flow.wires)
        for node_id in old:
            node = _get(nodes, node_id)
            params = {key: value for key, value in node.params.items() if key not in ("keep", "folder")}
            if node.action == BTTV:
                channel = params.pop("channel", "")
                reached = node.enabled and node.frozen is None and any(w.target == node_id and not w.entry
                                                                       for w in wires)
                if reached:
                    params["emotes"] = _put_list_before(nodes, wires, node, channel)
                else:
                    params["emotes"] = ""
                    _swap(nodes, replace(_get(nodes, node_id), note=_noted(node.note)))
            _swap(nodes, replace(_get(nodes, node_id), params=params))
            if _on(node.params.get("keep", True)):
                _put_keep_after(nodes, wires, _get(nodes, node_id), node.params.get("folder", FOLDERS[node.action]))
        return replace(flow, nodes=tuple(nodes), wires=tuple(wires))


def _old_shape(node: FlowNode, flow: Flow) -> bool:
    """Not upgraded yet: running the step again changes nothing."""
    if "keep" in node.params or "folder" in node.params:
        return True
    if node.action == BTTV:
        return "emotes" not in node.params
    reads = f"${{box.{node.id}.emoji_dict}}"
    return not any(n.action == KEEP and n.params.get("emoji_dict") == reads for n in flow.nodes)


def _put_list_before(nodes: list[FlowNode], wires: list[FlowWire], node: FlowNode, channel: Any) -> str:
    """Remembered value → (no value) BetterTTV emote list → (set) Remembered value → the box. Gives its Emotes."""
    x, y = node.box or (0.0, 0.0)
    _make_room(nodes, x - 1.0)
    remember, emote_list = _new_ids(nodes, 2)
    nodes.append(FlowNode(remember, REMEMBER, {"key": channel or "own", "value": f"${{box.{emote_list}.emotes}}",
                                               "group": LIST_GROUP, "max_age": LIST_MINUTES, "most": "10"},
                          box=(x, y)))
    nodes.append(FlowNode(emote_list, LIST, {"channel": channel} if channel else {}, box=(x, y + BELOW)))
    wires[:] = [replace(w, target=remember) if w.target == node.id and not w.entry else w for w in wires]
    wires += [FlowWire(remember, "found", node.id), FlowWire(remember, "no_value", emote_list),
              FlowWire(emote_list, DONE, remember, "set"), FlowWire(emote_list, "not_reached", node.id)]
    return f"${{box.{remember}.value}}"


def _put_keep_after(nodes: list[FlowNode], wires: list[FlowWire], node: FlowNode, folder: Any) -> None:
    x, y = node.box or (0.0, 0.0)
    _make_room(nodes, x)
    keep = _new_ids(nodes, 1)[0]
    nodes[:] = [replace(n, params=point_at(n.params, node.id, keep)) for n in nodes]
    wires[:] = [replace(w, source=keep) if w.source == node.id else w for w in wires]
    wires.append(FlowWire(node.id, DONE, keep))
    _swap(nodes, replace(_get(nodes, node.id), save_as=""))
    nodes.append(FlowNode(keep, KEEP, {"emoji_dict": f"${{box.{node.id}.emoji_dict}}", "folder": folder, **LIMITS},
                          enabled=node.enabled, save_as=node.save_as, box=(x + STEP, y)))


def _make_room(nodes: list[FlowNode], x: float) -> None:
    """Every box to the right of x moves one step further."""
    nodes[:] = [replace(n, box=(n.box[0] + STEP, n.box[1])) if n.box and n.box[0] > x else n for n in nodes]


def _new_ids(nodes: list[FlowNode], count: int) -> list[str]:
    taken, made = {n.id for n in nodes}, []
    for _ in range(count):
        made.append(free_id(taken))
        taken.add(made[-1])
    return made


def _get(nodes: list[FlowNode], node_id: str) -> FlowNode:
    return next(n for n in nodes if n.id == node_id)


def _swap(nodes: list[FlowNode], node: FlowNode) -> None:
    nodes[:] = [node if n.id == node.id else n for n in nodes]


def _on(keep: Any) -> bool:
    return keep is not False and str(keep).strip().casefold() not in ("false", "0", "no")


def _noted(note: str) -> str:
    return f"{note} · {NEEDS_LIST}" if note else NEEDS_LIST
