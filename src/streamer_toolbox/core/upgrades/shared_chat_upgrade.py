import re
from collections.abc import Callable
from dataclasses import replace

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_trigger import SHARED
from streamer_toolbox.core.flows.flow_wire import DONE, FlowWire
from streamer_toolbox.core.upgrades.settings_upgrade import SettingsUpgrade

SEND_CHAT, TWITCH_LABEL, TWITCH_CHAT = "event.send.chat", "Event: chat · Twitch", "twitch.chat"
HELPER_LABEL = "Twitch pfp and chat emotes"
NEW_VALUES = ("channel", "shared")
ICON = "channel_icon"
STEP = 300.0


class SharedChatUpgrade(SettingsUpgrade):
    """Settings version 11 (2026-12-01, docs/SETTINGS_CHANGES.md), his "build that. And update the default flow
    and events": Twitch's shared chat (a collab) comes through, with the channel a message was written in. The
    chat event type that came with the toolbox gets the values `channel`, `shared` and `channel_icon`.
    Event: chat · Twitch, as he has it (changed or not), gets only the new parts:
    - its Twitch chat Start box hears the shared chat too ({"shared": "*"}, unless it says something about it),
    - its Send chat boxes get channel and shared from that Start box where they have none,
    - his later 12-01 ("an icon for shared chat, where it shows where the message came from"): before its one
      Send chat box, If shared → the helper flow "Twitch pfp and chat emotes" for the channel → Choose value
      (the picture, or none) → Send chat's channel_icon. Only when the flow uses that helper (it is where the
      picture comes from) and Send chat has no channel_icon yet.
    Every other flow stays as it is: its chat triggers keep hearing the own chat only. `add_values()` adds the
    values (EventTypeStore.add_values) and gives the names it added."""

    version = 11
    about = "shared chat"

    def __init__(self, add_values: Callable[[], list[str]], flows: FlowLibrary | None = None) -> None:
        self._add_values = add_values
        self._flows = flows

    def run(self) -> list[str]:
        said = [f"the chat event got the value {name}" for name in self._add_values()]
        if self._flows is None:
            return said
        for flow in self._flows.all():
            changed = self.flow(flow)
            if changed != flow:
                self._flows.save(changed, flow.name)
                said.append(f"flow {flow.label!r}: hears the shared chat too, sends channel and shared"
                            + (" and the channel's icon" if _sends_icon(changed) and not _sends_icon(flow) else ""))
        return said

    def flow(self, flow: Flow) -> Flow:
        """Event: chat · Twitch with the new parts (an older export's too); any other flow as it is."""
        chat = [trigger for trigger in flow.triggers if trigger.kind == TWITCH_CHAT]
        if flow.label.casefold() != TWITCH_LABEL.casefold() or not chat:
            return flow
        start = chat[0].id
        triggers = tuple(replace(trigger, match={**trigger.match, SHARED: "*"})
                         if trigger.kind == TWITCH_CHAT and SHARED not in trigger.match else trigger
                         for trigger in flow.triggers)
        nodes = tuple(replace(node, params={**node.params, **{name: f"${{box.{start}.{name}}}"
                                                              for name in NEW_VALUES if name not in node.params}})
                      if node.action == SEND_CHAT else node for node in flow.nodes)
        return self._with_icon(replace(flow, triggers=triggers, nodes=nodes), start)

    def _with_icon(self, flow: Flow, start: str) -> Flow:
        sends = [node for node in flow.nodes if node.action == SEND_CHAT]
        helper = next((node.action for node in flow.nodes if self._is_helper(node.action)), None)
        if len(sends) != 1 or ICON in sends[0].params or helper is None:
            return flow
        send = sends[0]
        used = {node.id for node in flow.nodes} | {trigger.id for trigger in flow.triggers}
        check, picture, pick = _free_ids(used, 3)
        x, y = send.box if send.box else (0.0, 40.0)
        added = (FlowNode(check, "logic.if", {"left": f"${{box.{start}.shared}}", "op": "==", "right": "true"},
                          note="shared chat: where it came from", box=(x, y)),
                 FlowNode(picture, helper, {"user_id": f"${{box.{start}.channel_id}}",
                                            "user_login": f"${{box.{start}.channel_login}}"}, box=(x + STEP, y + 260)),
                 FlowNode(pick, "logic.choose", {"values": 2, "value_1": "", "value_2": f"${{box.{picture}.picture}}"},
                          note="the channel's picture, or none", box=(x + 2 * STEP, y)))
        moved = replace(send, params={**send.params, ICON: f"${{box.{pick}}}"}, box=(x + 3 * STEP, y))
        wires = tuple(replace(wire, target=check) if wire.target == send.id and not wire.entry else wire
                      for wire in flow.wires)
        wires += (FlowWire(check, "then", picture), FlowWire(check, "else", pick, "value_1"),
                  FlowWire(picture, DONE, pick, "value_2"), FlowWire(pick, DONE, send.id))
        nodes = tuple(moved if node.id == send.id else node for node in flow.nodes) + added
        return replace(flow, nodes=nodes, wires=wires)

    def _is_helper(self, action: str) -> bool:
        if not action.startswith("flow."):
            return False
        if self._flows is None:  # an export brought in without the library: by the name the toolbox gives it
            return action == "flow.twitch_pfp_and_chat_emotes"
        helper = self._flows.get(action.removeprefix("flow."))
        return helper is not None and helper.label == HELPER_LABEL


def _sends_icon(flow: Flow) -> bool:
    return any(ICON in node.params for node in flow.nodes if node.action == SEND_CHAT)


def _free_ids(used: set[str], count: int) -> list[str]:
    numbers = [int(m.group(1)) for m in (re.fullmatch(r"n(\d+)", box) for box in used) if m]
    first = max(numbers, default=0) + 1
    return [f"n{first + i}" for i in range(count)]
