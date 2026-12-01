from typing import Any

from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_wire import DONE, FlowWire

STEP = 300.0


def emote_loop(ids: tuple[str, str, str, str, str, str], emoji_dict: str, keep: dict[str, Any],
               at: tuple[float, float]) -> tuple[tuple[FlowNode, ...], tuple[FlowWire, ...]]:
    """The boxes that keep an emoji dictionary's pictures on this PC, one Keep media locally per picture (his
    12-01: no box only for Twitch; Create object + Set in object build the dictionary back up). `ids`: Create
    object, Object keys, For each, Get from object, Keep media locally, Set in object. A wire into the first runs
    it; the For each's done goes on, and ${box.<first>} is the dictionary with the kept addresses. `keep`: Keep
    media locally's folder / sizes / days."""
    create, keys, each, get, kept, put = ids
    x, y = at
    item = f"${{box.{each}.item}}"
    nodes = (FlowNode(create, "object.create", {}, note="the emotes, kept on this PC", box=(x, y)),
             FlowNode(keys, "object.keys", {"object": emoji_dict}, box=(x, y + 260)),
             FlowNode(each, "logic.for_each", {"items": f"${{box.{keys}}}"}, box=(x + STEP, y)),
             FlowNode(get, "object.get", {"object": emoji_dict, "key": item}, box=(x + STEP, y + 260)),
             FlowNode(kept, "media.keep_locally", {"url": f"${{box.{get}}}", "name": item, **keep},
                      box=(x + 2 * STEP, y + 160)),
             FlowNode(put, "object.set", {"object": f"${{box.{create}}}", "key": item,
                                          "value": f"${{box.{kept}.address}}"}, box=(x + 3 * STEP, y + 160)))
    wires = (FlowWire(create, DONE, each), FlowWire(each, "each", kept), FlowWire(kept, DONE, put))
    return nodes, wires
