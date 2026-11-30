import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.testing.test_item import BOX, CONNECTION, TRIGGER, TestItem
from streamer_toolbox.core.testing.test_list import CHECKS, TestList
from streamer_toolbox.devtools.tested.flow_checks import FlowChecks
from streamer_toolbox.devtools.tested.open_checks import OpenChecks

FLOW = '''label = "{label}"
wires = []

[[triggers]]
kind = "warudo.message"
id = "t1"
box = [20, 40]

[[nodes]]
id = "n1"
action = "logic.end"
box = [320, 40]
params = {{}}

[[nodes]]
id = "n2"
action = "{action}"
box = [620, 40]
params = {{}}
'''


class TestOpenChecks(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        root = Path(self._dir.name)
        self.flows = root / "flows"
        self.flows.mkdir()
        (self.flows / "one.toml").write_text(FLOW.format(label="One", action="vts.pin"), encoding="utf-8")
        (self.flows / "two.toml").write_text(FLOW.format(label="Two", action="flow.one"), encoding="utf-8")
        self.tested = TestList(root / "tested")
        self.tested.sync([TestItem(BOX, "logic.end", "End", file="flows/boxes/logic/flow"),
                          TestItem(BOX, "vts.pin", "Pin", file="flows/boxes/vts/items"),
                          TestItem(TRIGGER, "warudo.message", "Message", file="flows/triggers/warudo"),
                          TestItem(CONNECTION, "warudo", "Warudo", file="connections/warudo"),
                          TestItem(CONNECTION, "vtube_studio", "VTube Studio", file="connections/vtube_studio")])
        self.tested.set_check(f"{CONNECTION}:warudo", "works", True)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _tick(self, key: str, *checks: str) -> None:
        for check in checks:
            self.tested.set_check(key, check, True)

    def _report(self, *names: str) -> list[str]:
        return OpenChecks(self.tested, FlowChecks(self.flows), {"vts.pin"}).report(list(names))

    def test_only_what_is_open_grouped_by_what_it_lacks(self) -> None:
        self._tick(f"{BOX}:logic.end", "works", "understandable")
        self._tick(f"{TRIGGER}:warudo.message", *CHECKS)
        self.assertEqual(self._report("One"), [
            "One",
            "  Usable: End",
            "  WIP, WIP connection VTube Studio, Works, Understandable, Usable: Pin",
            "2 open in 1 of 1 flows"])

    def test_a_thing_in_two_flows_is_listed_once_and_a_flow_as_a_box_has_no_row(self) -> None:
        self._tick(f"{TRIGGER}:warudo.message", *CHECKS)
        self._tick(f"{BOX}:vts.pin", *CHECKS)
        self.tested.set_check(f"{CONNECTION}:vtube_studio", "works", True)
        lines = self._report()
        self.assertEqual(sum("End" in line for line in lines), 1)
        self.assertIn("  Works, Understandable, Usable: End (+1)", lines)
        self.assertFalse(any("flow.one" in line for line in lines))

    def test_nothing_open_and_an_unknown_flow(self) -> None:
        for key in (f"{BOX}:logic.end", f"{TRIGGER}:warudo.message"):
            self._tick(key, *CHECKS)
        self.assertEqual(self._report("Two", "nope"), ["no flow 'nope'", "nothing open in 1 flows"])

    def test_it_changes_nothing(self) -> None:
        files = sorted(Path(self._dir.name).rglob("*.*"))
        before = [(f, f.read_bytes()) for f in files]
        self._report()
        self.assertEqual(before, [(f, f.read_bytes()) for f in files])


if __name__ == "__main__":
    unittest.main()
