from urllib.parse import quote

from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_use import BUTTON, FLOW, TEMPLATE, FlowUse


class FlowUses:
    """Where a flow is used in the toolbox (his 12-21: "we need a button (and info) to show where the flow is
    used"): the flows and templates with a box of it, and the Live buttons that start it. Looked up fresh each
    time, from what is saved. Programs outside (SAMMI, Kit, the API) start a flow by its action name; the
    toolbox can't look into them."""

    def __init__(self, flows: FlowLibrary, deck: DeckStore) -> None:
        self._flows = flows
        self._deck = deck

    def of(self, name: str, without: frozenset[str] = frozenset()) -> list[FlowUse]:
        """Flows first (A-Z), then Live buttons (page by page), then templates. without: flows that don't count
        (the ones deleted together with it)."""
        action = f"flow.{name}"
        uses = []
        for flow in self._flows.all():
            if flow.name not in without and (boxes := _boxes(flow, action)):
                off = not flow.enabled or self._flows.folder_settings.off(flow.folder) or _all_off(boxes)
                where = " · ".join(filter(None, (flow.folder, _named(boxes))))
                uses.append(FlowUse(FLOW, flow.label, where, f"/flows/edit?flow={quote(flow.name, safe='')}", off))
        for page in self._deck.load().pages:
            uses += [FlowUse(BUTTON, button.label or button.id, f"page {page.name}",
                             f"/?show={quote(page.name, safe='')}")
                     for button in page.buttons if button.action == action]
        for template in self._flows.templates():
            if boxes := _boxes(template, action):
                uses.append(FlowUse(TEMPLATE, template.label, _named(boxes), "/flows", _all_off(boxes)))
        return uses


def _boxes(flow: Flow, action: str) -> list[FlowNode]:
    return [node for node in flow.nodes if node.action == action]


def _all_off(boxes: list[FlowNode]) -> bool:
    return not any(box.enabled and box.frozen is None for box in boxes)


def _named(boxes: list[FlowNode]) -> str:
    return ("box " if len(boxes) == 1 else "boxes ") + ", ".join(box.id for box in boxes)
