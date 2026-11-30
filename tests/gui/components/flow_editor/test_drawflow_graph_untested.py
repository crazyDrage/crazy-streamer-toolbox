import unittest

from streamer_toolbox.core.flows.flow_trigger import FlowTrigger
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.gui.components.flow_editor.drawflow_graph import DrawflowGraph
from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft
from streamer_toolbox.gui.components.flow_editor.node_draft import NodeDraft


class TestDrawflowGraphUntested(unittest.TestCase):
    def test_only_a_box_nobody_has_said_works_gets_the_flask(self) -> None:
        graph = DrawflowGraph(lambda action, params: ("done",), lambda a: a,
                              untested_of=lambda node: node.action == "web.request")
        draft = FlowDraft("f", "F", nodes=[NodeDraft("n1", "web.request"), NodeDraft("n2", "logic.wait")],
                          wires=[FlowWire("start", "out", "n1"), FlowWire("n1", "done", "n2")])
        nodes = graph.build(draft)["drawflow"]["Home"]["data"]
        html = {node["name"]: node["html"] for node in nodes.values()}
        self.assertIn("tb-untested", html["n1"])
        self.assertIn("Not tested yet", html["n1"])
        self.assertNotIn("tb-untested", html["n2"])

    def test_a_start_box_with_an_untested_trigger_gets_it_too(self) -> None:
        graph = DrawflowGraph(lambda action, params: ("done",), lambda a: a,
                              start_untested=lambda box: box == "t1")
        draft = FlowDraft("f", "F", nodes=[NodeDraft("n1", "logic.wait")],
                          wires=[FlowWire("t1", "out", "n1"), FlowWire("t2", "out", "n1")])
        draft.triggers = [FlowTrigger("twitch.ad_coming", {}, "t1"), FlowTrigger("twitch.chat", {}, "t2")]
        nodes = graph.build(draft)["drawflow"]["Home"]["data"]
        html = {node["name"]: node["html"] for node in nodes.values()}
        self.assertIn("tb-untested", html["t1"])
        self.assertNotIn("tb-untested", html["t2"])
