from collections.abc import Callable
from dataclasses import replace
from typing import Any

from streamer_toolbox.core.alerts.alert_input import AlertInput
from streamer_toolbox.core.alerts.alert_store import AlertStore
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.upgrades.settings_upgrade import SettingsUpgrade
from streamer_toolbox.core.widgets.widget_store import WidgetStore

OLD, NEW = "cheer", "donation"
OLD_SEND, NEW_SEND = "event.send.cheer", "event.send.donation"
OLD_LIST, NEW_LIST = "event_cheer_platforms_with_own_flow", "event_donation_platforms_with_own_flow"
OLD_TEXT, NEW_TEXT = "{user} cheered {amount} bits!", "{user} donated {amount} {currency}!"


class DonationUpgrade(SettingsUpgrade):
    """Settings version 15 (2026-12-27, docs/SETTINGS_CHANGES.md), his "for all platforms one common name": the
    Any platform event `cheer` (Twitch Bits only) is `donation` now (Bits, Super Chat, Super Sticker, rant,
    Fansly tip), with `amount` and `currency` instead of `bits`.
    - flows: a Start box `cheer` becomes `donation` and what it gave as bits is its amount; a Send cheer box
      becomes Send donation (bits → amount, plus the currency); the toolbox's "Event: cheer" flow is called
      "Event: donation";
    - Overlay → Events: the type cheer, if it is still the toolbox's, is the type donation (`replace_type`);
      sub is heard as sponsor-latest too (`sub_names`, a YouTube member in StreamElements' words);
    - an alert on cheer is on donation (its bits input is amount, a currency input follows; the starter's words
      and name become the donation ones);
    - a widget that got cheer gets donation."""

    version = 15
    about = "cheer is donation"

    def __init__(self, flows: FlowLibrary, alerts: AlertStore, widgets: WidgetStore,
                 replace_type: Callable[[], bool], sub_names: Callable[[], list[str]]) -> None:
        self._flows = flows
        self._alerts = alerts
        self._widgets = widgets
        self._replace_type = replace_type
        self._sub_names = sub_names

    def run(self) -> list[str]:
        said = ["Overlay → Events: cheer is donation"] if self._replace_type() else []
        if self._sub_names():
            said.append("Overlay → Events: sub is heard as sponsor-latest too (YouTube)")
        for flow in self._flows.all():
            changed = self.flow(flow)
            if changed != flow:
                self._flows.save(changed, flow.name)
                said.append(f"flow {flow.label!r}: cheer is donation")
        for rule in self._alerts.all():
            if rule.event == OLD:
                self._alerts.save(_alert(rule))
                said.append(f"alert {rule.name!r}: on donation")
        for name in self._widgets.names():
            widget = self._widgets.get(name)
            if widget is not None and widget.events and OLD in widget.events:
                events = tuple(dict.fromkeys(NEW if e == OLD else e for e in widget.events))
                self._widgets.save(replace(widget, events=events))
                said.append(f"widget {name!r}: gets donation")
        return said

    def flow(self, flow: Flow) -> Flow:
        starts = {t.id for t in flow.triggers if t.kind == OLD}
        if not starts and not any(n.action == OLD_SEND for n in flow.nodes) and \
                flow.label.casefold() != "event: cheer":
            return flow
        triggers = tuple(replace(t, kind=NEW) if t.id in starts else t for t in flow.triggers)
        nodes = tuple(replace(n, params=_send_params(n.params) if n.action == OLD_SEND else n.params,
                              action=NEW_SEND if n.action == OLD_SEND else n.action) for n in flow.nodes)
        nodes = tuple(replace(n, params=_amounts(n.params, starts)) for n in nodes)
        label = "Event: donation" if flow.label.casefold() == "event: cheer" else flow.label
        description = flow.description.replace("'cheer'", "'donation'").replace("every cheer", "every donation") \
            .replace(OLD_LIST, NEW_LIST)
        return replace(flow, triggers=triggers, nodes=nodes, label=label, description=description)


def _send_params(params: dict[str, Any]) -> dict[str, Any]:
    """A Send cheer box's fields as Send donation's: bits is the amount, the currency comes from the same box."""
    kept = {key: value for key, value in params.items() if key != "bits"}
    if "bits" in params:
        kept.setdefault("amount", params["bits"])
        given = str(params["bits"])
        kept.setdefault("currency", given.replace(".bits}", ".currency}") if given.endswith(".bits}") else "bits")
    return kept


def _amounts(value: Any, starts: set[str]) -> Any:
    """Every ${box.<start>.bits} of a cheer Start box as its amount; the old list variable's name as the new."""
    if isinstance(value, str):
        for start in starts:
            value = value.replace(f"${{box.{start}.bits}}", f"${{box.{start}.amount}}")
        return value.replace(OLD_LIST, NEW_LIST)
    if isinstance(value, dict):
        return {key: _amounts(item, starts) for key, item in value.items()}
    if isinstance(value, list):
        return [_amounts(item, starts) for item in value]
    return value


def _alert(rule):
    inputs = []
    for given in rule.inputs:
        inputs.append(replace(given, name="amount") if given.name == "bits" else given)
        if given.name == "bits" and not any(i.name == "currency" for i in rule.inputs):
            inputs.append(AlertInput("currency", "text", "bits", False))
    items = tuple(replace(item, text=NEW_TEXT) if item.kind == "text" and item.text == OLD_TEXT else item
                  for item in rule.items)
    name = "Donation" if rule.name == "Cheer" else rule.name
    return replace(rule, inputs=tuple(inputs), items=items, event=NEW, name=name)
