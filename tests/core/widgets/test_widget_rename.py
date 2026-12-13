import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.variables.variable_store import VariableStore
from streamer_toolbox.core.widgets.widget import Widget
from streamer_toolbox.core.widgets.widget_rename import WidgetRename
from streamer_toolbox.core.widgets.widget_store import WidgetStore


class TestWidgetRename(unittest.TestCase):
    def test_the_flows_sending_only_to_it_follow_the_new_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            actions = ActionRegistry()
            flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"),
                                FlowRunner(actions, VariableStore(folder / "variables.json")), actions)
            store = WidgetStore(folder / "widgets")
            store.save(Widget("chat"))
            flows.save(Flow("send", "Send", (FlowNode("n1", "event.send.chat", {"only_to": "widget chat"}),
                                              FlowNode("n2", "event.send.chat", {"only_to": "widget chat_2"}))))
            flows.save(Flow("other", "Other", (FlowNode("n1", "a.b", {"text": "widget chat is nice"}),)))
            self.assertEqual(["Send"], WidgetRename(store, flows).rename("chat", "chatbox"))
            self.assertEqual(["widget chatbox", "widget chat_2"],
                             [n.params["only_to"] for n in flows.get("send").nodes])
            self.assertEqual("widget chat is nice", flows.get("other").nodes[0].params["text"])
            self.assertEqual(["chatbox"], store.names())


if __name__ == "__main__":
    unittest.main()
