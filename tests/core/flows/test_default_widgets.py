import json
import re
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.connections.twitch_connection import TwitchConnection
from streamer_toolbox.core.flows.default_flows import DefaultFlows
from streamer_toolbox.core.widgets.widget_store import WidgetStore

SHIPPED = Path(__file__).parents[3] / "src" / "streamer_toolbox" / "connections" / "twitch" / "default_widgets"


class TestDefaultWidgets(unittest.TestCase):
    """His 12-01: "add the testing widget to the default flow for twitch": a connection's ready-made widgets come
    with "Add default flows" (DefaultFlows.add_widget)."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.widgets = WidgetStore(Path(self._dir.name) / "widgets")
        self.defaults = DefaultFlows(library=None, widgets=self.widgets)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_twitch_ships_its_chat_widget_and_it_is_copied_in(self) -> None:
        self.assertEqual(SHIPPED, TwitchConnection.default_widgets(None))
        [(name, about)] = self.defaults.widgets_in(SHIPPED)
        self.assertEqual("twitch_chat", name)
        self.assertIn("shared chat", about)
        self.assertFalse(self.defaults.widget_there(name))
        self.assertTrue(self.defaults.add_widget(SHIPPED, name))
        self.assertTrue(self.defaults.widget_there(name))
        widget = self.widgets.get(name)
        self.assertEqual(("chat", "chat_deleted"), tuple(widget.events))
        self.assertFalse((Path(self._dir.name) / "widgets" / name / "about.txt").exists())  # only for the window

    def test_the_chat_widget_shows_the_shared_chats_channel_icon_only_when_there(self) -> None:
        text = (SHIPPED / "twitch_chat" / "widget.js").read_text(encoding="utf-8")
        shown = json.loads(re.fullmatch(r"TOOLBOX_ELEMENT\.show\((.*)\);", text, re.DOTALL).group(1))
        entry = shown["configStates"][0]["settings"]["compositeFields"]["Chat"]["toolbox"]["list"]["entries"][0]
        # his testing widget of 12-02: the picture first, then the channel icon (gone when empty), role, name
        icon = next(c for c in entry["table"]["cells"] if c.get("address") == "{channel_icon}")
        self.assertEqual(("image", True), (icon["kind"], icon["hide_empty"]))
        self.assertTrue({"channel", "shared", "channel_icon", "role_icon", "picture"}
                        <= {v["name"] for v in entry["values"]})

    def test_without_widgets_or_a_folder_there_are_none(self) -> None:
        self.assertEqual([], DefaultFlows(library=None).widgets_in(SHIPPED))
        self.assertEqual([], self.defaults.widgets_in(None))


if __name__ == "__main__":
    unittest.main()
