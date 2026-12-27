import asyncio
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.widgets.element_design import ElementDesign
from streamer_toolbox.core.widgets.widget import Widget
from streamer_toolbox.core.widgets.widget_hub import WidgetHub
from streamer_toolbox.core.widgets.widget_item_actions import NAME, WidgetItemActions
from streamer_toolbox.core.widgets.widget_store import WidgetStore

ELEMENT_PAGE = '<div id="toolbox-element"></div><script src="/static/overlay/element.js"></script>'


class WidgetItemActionsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.store = WidgetStore(Path(self.folder.name))
        design = ElementDesign.new()
        self.text = design.add(0, "text")
        self.heart = design.add(0, "text")
        design.rename(0, self.heart, "heart")
        design.set_hidden(0, "heart", True)
        self.store.save(Widget("heart_rate", ELEMENT_PAGE, "", design.to_js(), {}))
        self.store.save(Widget("custom", "<div>mine</div>", "", "console.log(1)", {}))
        self.hub = WidgetHub()
        self.page = self.hub.listen("heart_rate")
        self.other = self.hub.listen("custom")
        self.items = WidgetItemActions(self.store, self.hub)

    def tearDown(self):
        self.folder.cleanup()

    def _told(self) -> list[dict]:
        found = []
        while not self.page.empty():
            found.append(self.page.get_nowait())
        return found

    def test_choices_are_grouped_by_editor_widget(self):
        self.assertEqual(asyncio.run(self.items.choices()),
                         {"heart_rate": {f"heart_rate/{self.text}": self.text, "heart_rate/heart": "heart"}})

    def test_show_tells_the_pages_and_later_pages_get_it_too(self):
        self.assertEqual(self.items.run("heart_rate/heart", "show"), {"shown": True, "pages": 1})
        self.assertEqual(self._told(), [{"type": "items", "shown": {"heart": True}}])
        self.assertTrue(self.other.empty())
        self.assertIn({"type": "items", "shown": {"heart": True}}, self.hub.greeting("heart_rate"))
        self.assertNotIn("items", [m["type"] for m in self.hub.greeting("custom")])

    def test_switch_starts_from_how_the_piece_starts(self):
        self.assertTrue(self.items.run("heart_rate/heart", "switch")["shown"])  # it started hidden
        self.assertFalse(self.items.run("heart_rate/heart", "switch")["shown"])
        self.assertFalse(self.items.run(f"heart_rate/{self.text}", "switch")["shown"])  # it started shown

    def test_hide(self):
        self.assertEqual(self.items.run(f"heart_rate/{self.text}", "hide")["shown"], False)
        self.assertEqual(self.hub.item_shown("heart_rate", self.text), False)

    def test_wrong_items(self):
        for item, error in (("", ValueError), ("heart_rate", ValueError), ("custom/x", KeyError),
                            ("gone/heart", KeyError), ("heart_rate/nothing", KeyError)):
            with self.subTest(item=item), self.assertRaises(error):
                self.items.run(item, "show")
        with self.assertRaises(ValueError):
            self.items.run("heart_rate/heart", "blink")

    def test_the_box(self):
        actions = ActionRegistry()
        self.items.add_to(actions)
        result = asyncio.run(actions.run(NAME, item="heart_rate/heart", how="show"))
        self.assertEqual(result, {"shown": True, "pages": 1})


if __name__ == "__main__":
    unittest.main()
