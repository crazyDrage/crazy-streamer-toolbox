import json
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_folders import FlowFolders
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.flow_trigger import FlowTrigger
from streamer_toolbox.core.flows.flow_wire import FlowWire
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestFlowOrder(unittest.TestCase):
    """His 11-23: Duplicate, Copy and Paste in a flow's right click menu; "past will past the copy above the current
    item"."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.library = self._library()
        for name in ("alpha", "beta", "gamma"):
            self.library.save(Flow(name, name.title(), folder="Fun"))
        self.library.save(Flow("other", "Other"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _library(self) -> FlowLibrary:
        actions = ActionRegistry()
        runner = FlowRunner(actions, VariableStore(self.folder / "variables.json"))
        library = FlowLibrary(FlowStore(self.folder / "flows"), FlowStore(self.folder / "flow_templates"), runner,
                              actions)
        library.load()
        return library

    def _fun(self, library: FlowLibrary | None = None) -> list[str]:
        library = library or self.library
        return [f.label for f in library.in_order([f for f in library.all() if f.folder == "Fun"])]

    def test_a_folder_stays_a_to_z_until_something_is_pasted(self) -> None:
        self.assertEqual(self._fun(), ["Alpha", "Beta", "Gamma"])
        self.assertNotIn("order", self._saved())

    def _saved(self) -> dict:
        path = self.folder / "flow_folders.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def test_paste_lands_right_above_the_flow_and_stays_after_a_restart(self) -> None:
        made = self.library.paste_above(self.library.get("alpha"), "gamma")
        self.assertEqual(made.label, "Alpha copy")
        self.assertEqual(self._fun(), ["Alpha", "Beta", "Alpha copy", "Gamma"])
        self.assertEqual(self._fun(self._library()), ["Alpha", "Beta", "Alpha copy", "Gamma"])

    def test_paste_goes_into_the_folder_of_the_flow_it_lands_on(self) -> None:
        made = self.library.paste_above(self.library.get("other"), "beta")
        self.assertEqual(made.folder, "Fun")
        self.assertEqual(self._fun(), ["Alpha", "Other copy", "Beta", "Gamma"])
        self.assertEqual(self.library.get("other").folder, "")

    def test_pasting_twice_gives_two_names_and_the_copy_has_its_triggers_switched_off(self) -> None:
        node = FlowNode("n1", "a.b")
        flow = Flow("t", "Timer", (node,), (FlowWire("t1", "out", "n1"),), triggers=(FlowTrigger("x.y", id="t1"),))
        self.library.save(flow)
        first = self.library.paste_above(flow, "beta")
        second = self.library.paste_above(flow, "beta")
        self.assertEqual((first.label, second.label), ("Timer copy", "Timer copy 2"))
        self.assertEqual((first.triggers, first.wires), (flow.triggers, flow.wires))
        self.assertFalse(first.triggers_enabled)
        self.assertTrue(self.library.get("t").triggers_enabled)
        self.assertEqual(self.library.get("t").triggers, flow.triggers)
        self.assertEqual(self._fun(), ["Alpha", "Timer copy", "Timer copy 2", "Beta", "Gamma"])

    def test_duplicate_stays_next_to_it_in_a_folder_with_an_order(self) -> None:
        self.library.paste_above(self.library.get("gamma"), "alpha")
        self.library.duplicate(self.library.get("alpha"))
        self.assertEqual(self._fun(), ["Gamma copy", "Alpha", "Alpha copy", "Beta", "Gamma"])

    def test_a_new_flow_comes_last_a_deleted_one_leaves_and_a_rename_keeps_its_place(self) -> None:
        self.library.paste_above(self.library.get("gamma"), "alpha")
        self.library.save(Flow("aaa", "Aaa", folder="Fun"))
        self.assertEqual(self._fun()[-1], "Aaa")
        self.library.delete("alpha")
        self.assertEqual(self._fun(), ["Gamma copy", "Beta", "Gamma", "Aaa"])
        self.library.save(Flow("renamed", "Renamed", folder="Fun"), "beta")
        self.assertEqual(self._fun(), ["Gamma copy", "Renamed", "Gamma", "Aaa"])

    def test_a_renamed_folder_keeps_its_order(self) -> None:
        self.library.paste_above(self.library.get("gamma"), "alpha")
        self.library.rename_folder("Fun", "Games")
        names = [f.label for f in self.library.in_order([f for f in self.library.all() if f.folder == "Games"])]
        self.assertEqual(names, ["Gamma copy", "Alpha", "Beta", "Gamma"])

    def test_an_old_settings_file_without_an_order_still_reads(self) -> None:
        path = self.folder / "old.json"
        path.write_text('{"hidden": ["A"], "off": []}', encoding="utf-8")
        folders = FlowFolders(path)
        self.assertTrue(folders.hidden("A"))
        self.assertEqual(folders.in_order("A", ["x", "y"]), ["x", "y"])


if __name__ == "__main__":
    unittest.main()
