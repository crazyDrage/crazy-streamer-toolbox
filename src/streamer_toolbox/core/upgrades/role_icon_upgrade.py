from collections.abc import Callable

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.upgrades.settings_upgrade import SettingsUpgrade

SEND_CHAT, TWITCH_LABEL, HELPER_LABEL = "event.send.chat", "Event: chat · Twitch", "Twitch pfp and chat emotes"
FROM_HELPER = {"picture": "${box.n2.picture}", "emoji_dict": "${box.n2.emoji_dict}"}


class RoleIconUpgrade(SettingsUpgrade):
    """Settings version 10 (2026-11-30, docs/SETTINGS_CHANGES.md), his "Update the default twitch events for it":
    the chat event type that came with the toolbox gets the value `role_icon` (a picture's address for the
    chatter's role), and Event: chat · Twitch, as the toolbox made it and nobody changed, is made new: a Switch on
    the role, a Static file box per role (None to start with), Choose → Send chat's role_icon. A Twitch flow
    changed by hand, and the main Event: chat, stay as they are.
    `add_values()` adds the value (EventTypeStore.add_values) and gives the names it added; `rebuild_twitch()`
    makes the platform flows new (EventFlows.update_platform_flows)."""

    version = 10
    about = "role icon"

    def __init__(self, add_values: Callable[[], list[str]], flows: FlowLibrary | None = None,
                 rebuild_twitch: Callable[[], None] | None = None) -> None:
        self._add_values = add_values
        self._flows = flows
        self._rebuild_twitch = rebuild_twitch

    def run(self) -> list[str]:
        said = [f"the chat event got the value {name}" for name in self._add_values()]
        if self._flows is None or self._rebuild_twitch is None:
            return said
        made = [flow for flow in self._flows.all() if self._as_made(flow)]
        if made:
            self._rebuild_twitch()
            said += [f"flow {flow.label!r}: made new (a role icon per role)" for flow in made]
        return said

    def _as_made(self, flow: Flow) -> bool:
        """Event: chat · Twitch as versions 6 to 9 made it: Start → the helper flow's box → Send chat, each value
        from the Start box's field of the same name, picture and emoji_dict from the helper."""
        by_id = {node.id: node for node in flow.nodes}
        if flow.label != TWITCH_LABEL or set(by_id) != {"n1", "n2"} or by_id["n1"].action != SEND_CHAT:
            return False
        if not by_id["n2"].action.startswith("flow."):
            return False
        helper = self._flows.get(by_id["n2"].action.removeprefix("flow."))
        params = by_id["n1"].params
        return (helper is not None and helper.label == HELPER_LABEL and "role_icon" not in params
                and set(flow.wires) == {FlowWire("t1", "out", "n2"), FlowWire("n2", "done", "n1")}
                and all(value == FROM_HELPER.get(key, f"${{box.t1.{key}}}") for key, value in params.items()))
