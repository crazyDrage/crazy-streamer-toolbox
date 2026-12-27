import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.deck.deck import Deck
from streamer_toolbox.core.deck.deck_button import DeckButton
from streamer_toolbox.core.deck.deck_page import DeckPage
from streamer_toolbox.core.deck.deck_store import DeckStore
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_use import BUTTON, FLOW, TEMPLATE, FlowUse
from streamer_toolbox.core.flows.flow_uses import FlowUses


class TestFlowUses(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"), Mock(),
                                 Mock(spec=ActionRegistry))
        self.deck = DeckStore(folder / "live_deck.json", lambda: [])
        self.deck.save(Deck([DeckPage("Fun & more", [DeckButton("Clip", "flow.clip"), DeckButton("x", "flow.clip_2")])]))
        self.uses = FlowUses(self.flows, self.deck)

    def test_flows_buttons_and_templates_that_run_it(self) -> None:
        self.flows.save(Flow("clip", "Clip"))
        self.flows.save(Flow("so", "Shoutout", (FlowNode("n1", "flow.clip"), FlowNode("n2", "a.x"),
                                                FlowNode("n4", "flow.clip")), folder="Twitch"))
        self.flows.save(Flow("other", "Other", (FlowNode("n1", "flow.clip_2"),)))  # only starts like it
        self.flows.save_template(Flow("so_template", "SO", (FlowNode("n1", "flow.clip"),)))
        self.assertEqual(self.uses.of("clip"), [
            FlowUse(FLOW, "Shoutout", "Twitch · boxes n1, n4", "/flows/edit?flow=so"),
            FlowUse(BUTTON, "Clip", "page Fun & more", "/?show=Fun%20%26%20more"),
            FlowUse(TEMPLATE, "SO", "box n1", "/flows")])
        self.assertEqual(self.uses.of("so"), [])

    def test_flows_deleted_together_do_not_count(self) -> None:
        self.flows.save(Flow("clip", "Clip", (FlowNode("n1", "flow.clip"),)))  # runs itself again
        self.flows.save(Flow("so", "Shoutout", (FlowNode("n1", "flow.clip"),)))
        self.assertEqual([u.title for u in self.uses.of("clip", frozenset({"clip"})) if u.kind == FLOW], ["Shoutout"])
        self.assertEqual([u.kind for u in self.uses.of("clip", frozenset({"clip", "so"}))], [BUTTON])

    def test_a_switched_off_flow_or_box_is_said(self) -> None:
        self.flows.save(Flow("a", "A", (FlowNode("n1", "flow.clip"),), enabled=False))
        self.flows.save(Flow("b", "B", (FlowNode("n1", "flow.clip", enabled=False),)))
        self.flows.save(Flow("c", "C", (FlowNode("n1", "flow.clip", enabled=False), FlowNode("n2", "flow.clip"))))
        self.assertEqual([(u.title, u.off) for u in self.uses.of("clip") if u.kind == FLOW],
                         [("A", True), ("B", True), ("C", False)])


if __name__ == "__main__":
    unittest.main()
