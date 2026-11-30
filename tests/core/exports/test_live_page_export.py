import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.deck.deck import Deck
from streamer_toolbox.core.deck.deck_button import GO_TO_PAGE, DeckButton
from streamer_toolbox.core.deck.deck_page import DeckPage
from streamer_toolbox.core.exports.export_importer import onto_page
from streamer_toolbox.core.exports.import_row import BOTH, NEW, REPLACE, TAKEN
from streamer_toolbox.core.exports.toolbox_export import ToolboxExport
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from tests.fakes.toolbox_settings import ToolboxSettings


class TestLivePageExport(unittest.TestCase):
    """His round 98: "Live page/buttons: The page itself and every button should get an export/import version"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        self.mine = ToolboxSettings(folder / "mine")
        self.theirs = ToolboxSettings(folder / "theirs")
        self.mine.flows.save(Flow("scene_human", "obs scene - human", (FlowNode("n1", "sound.play"),)))
        self.mine.deck.save(Deck([DeckPage("Scenes", [
            DeckButton("Human", "flow.scene_human", x=3, y=1),
            DeckButton("Back", GO_TO_PAGE, params={"page": "Scenes"}, x=0, y=0)], columns=6, rows=3,
            background="#123456")]))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _export(self, kind: str, key: str) -> ToolboxExport:
        parts = self.mine.finder.connected([(kind, key)])
        return ToolboxExport.from_text(self.mine.finder.export("Scenes", parts).to_text())

    def test_a_page_brings_its_look_its_buttons_and_their_flows(self) -> None:
        export = self._export("page", "Scenes")
        self.assertEqual({("page", "Scenes"), ("button", "Scenes/0"), ("button", "Scenes/1"), ("flow", "scene_human")},
                         {(e["kind"], e["key"]) for e in export.entries})
        self.theirs.importer.run(export)
        page = self.theirs.deck.load().page("Scenes")
        self.assertEqual((6, 3, "#123456"), (page.columns, page.rows, page.background))
        self.assertEqual([("Human", 3, 1), ("Back", 0, 0)], [(b.label, b.x, b.y) for b in page.buttons])  # spots kept
        self.assertIsNotNone(self.theirs.flows.get("scene_human"))

    def test_a_taken_page_kept_both_gets_a_new_name_and_its_buttons_follow(self) -> None:
        export = self._export("page", "Scenes")
        rows = {row.id: row for row in self.mine.importer.rows(export)}
        self.assertEqual((TAKEN, BOTH), (rows[("page", "Scenes")].state, rows[("page", "Scenes")].choice))
        self.mine.importer.run(export, {("page", "Scenes"): BOTH})
        deck = self.mine.deck.load()
        self.assertEqual(["Scenes", "Scenes 2"], [p.name for p in deck.pages])
        copy = deck.page("Scenes 2")
        self.assertEqual(["Human", "Back"], [b.label for b in copy.buttons])
        self.assertEqual("Scenes 2", copy.buttons[1].params["page"])  # its own page, not the old one
        self.assertEqual(2, len(deck.page("Scenes").buttons))  # his page as it was

    def test_a_replaced_page_has_only_the_exports_buttons(self) -> None:
        export = self._export("page", "Scenes")
        deck = self.mine.deck.load()
        deck.page("Scenes").buttons.append(DeckButton("Mine only", "flow.scene_human"))
        self.mine.deck.save(deck)
        self.mine.importer.run(export, {("page", "Scenes"): REPLACE})
        self.assertEqual(["Human", "Back"], [b.label for b in self.mine.deck.load().page("Scenes").buttons])

    def test_a_button_brings_its_flow_and_onto_page_puts_it_where_he_imports(self) -> None:
        export = self._export("button", "Scenes/0")
        self.assertEqual({("button", "Scenes/0"), ("flow", "scene_human")},
                         {(e["kind"], e["key"]) for e in export.entries})
        self.theirs.deck.save(Deck([DeckPage("Main")]))
        moved = onto_page(export, "Main")
        self.assertEqual([NEW, NEW], [row.state for row in self.theirs.importer.rows(moved)])
        self.theirs.importer.run(moved)
        deck = self.theirs.deck.load()
        self.assertEqual(["Human"], [b.label for b in deck.page("Main").buttons])
        self.assertIsNone(deck.page("Scenes"))

    def test_onto_page_drops_the_page_part(self) -> None:
        moved = onto_page(self._export("page", "Scenes"), "Main")
        self.assertNotIn("page", [e["kind"] for e in moved.entries])
        self.assertEqual({"Main"}, {e["data"]["page"] for e in moved.entries if e["kind"] == "button"})


if __name__ == "__main__":
    unittest.main()
