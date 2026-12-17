import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.upgrades.all_sources_upgrade import AllSourcesUpgrade
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestAllSourcesUpgrade(unittest.TestCase):
    """Settings version 14, his 12-15: Where is a source without a source becomes Everything in all scenes."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        folder = Path(self._dir.name)
        actions = ActionRegistry()
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"),
                                 FlowRunner(actions, VariableStore(folder / "variables")), actions)
        self.flows.load()
        self.upgrade = AllSourcesUpgrade(self.flows)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_an_empty_source_becomes_the_box_for_all_with_the_same_id(self) -> None:
        self.flows.save(Flow("f", "F", (
            FlowNode("n1", "obs.sources_in_scenes", {"source": ""}, box=(10.0, 20.0)),
            FlowNode("n2", "obs.sources_in_scenes", {}),
            FlowNode("n3", "obs.sources_in_scenes", {"source": "so-event"}),
            FlowNode("n4", "obs.sources_in_scenes", {"source": "${box.input.source_name}"}),
            FlowNode("n5", "obs.set_sources_visible", {"places": "${box.n1}"}))))
        said = self.upgrade.run()
        nodes = {node.id: node for node in self.flows.get("f").nodes}
        self.assertEqual(["flow 'F': Where is a source without a source is Everything in all scenes"], said)
        self.assertEqual((nodes["n1"].action, nodes["n1"].params, nodes["n1"].box),
                         ("obs.all_sources_in_scenes", {}, (10.0, 20.0)))
        self.assertEqual(nodes["n2"].action, "obs.all_sources_in_scenes")
        self.assertEqual(nodes["n3"].action, "obs.sources_in_scenes")
        self.assertEqual(nodes["n4"].action, "obs.sources_in_scenes")  # wired: its value is only known at run time
        self.assertEqual(nodes["n5"].params, {"places": "${box.n1}"})
        self.assertEqual([], self.upgrade.run())  # a second run changes nothing

    def test_an_imported_flow_gets_the_same(self) -> None:
        old = Flow("f", "F", (FlowNode("n1", "obs.sources_in_scenes", {"source": " "}),))
        self.assertEqual(self.upgrade.flow(old).nodes[0].action, "obs.all_sources_in_scenes")


if __name__ == "__main__":
    unittest.main()
