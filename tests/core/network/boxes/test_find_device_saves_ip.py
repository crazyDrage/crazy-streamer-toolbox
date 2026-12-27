import asyncio
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import AsyncMock, Mock

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.boxes.end import End
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.network.boxes.find_device import FindDevice
from streamer_toolbox.core.network.network_finder import NetworkFinder
from streamer_toolbox.core.variables.variable_store import VariableStore

MAC, OLD, NEW = "aa:bb:cc:00:00:01", "10.0.0.9", "10.0.0.12"
FLOW = f"""label = "Plug strip"
folder = "smart home"
description = "Switches a plug"
cooldown = 2
start_box = [-441, -33]
input_box = [-446, 323]
wires = [
    {{from = "start", port = "out", to = "n1"}},
    {{from = "t1", port = "out", to = "n1"}},
    {{from = "n1", port = "found", to = "end"}},
    {{from = "n1", port = "not_found", to = "n2"}},
]

[[inputs]]
name = "plug_nr"
default = "1"

[[triggers]]
kind = "twitch.chat"
id = "t1"
message = "!plug {OLD}"
box = [-441, 90]

[[groups]]
id = "g1"
label = "Lamp"
color = "blue"
box = [0, 0]
size = [420, 280]

[[nodes]]
id = "n1"
action = "network.find_device"
note = "was {OLD}"
box = [10, 20]
params = {{device = {{name = "strip", ip = "{OLD}", mac = "{MAC}"}}, mac = "{MAC}", ip = "{OLD}", save_ip = true, seconds = 5.0}}

[[nodes]]
id = "n2"
action = "network.find_device"
box = [10, 300]
params = {{mac = "aa:bb:cc:00:00:02", ip = "{OLD}", save_ip = true}}

[[nodes]]
id = "end"
action = "logic.end"
box = [800, 0]
params = {{ip = "${{box.n1.ip}}", text = "http://{OLD}"}}
"""


class TestFindDeviceSavesIp(unittest.IsolatedAsyncioTestCase):
    """His 12-21: "add a flag in Network · Find device which is updating the IP address setting on IP change.
    everything else should stay the same. Make sure to test it, and that nothing else in the flow changes"."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        self.file = folder / "flows" / "plug.toml"
        self.file.parent.mkdir()
        self.file.write_text(FLOW, encoding="utf-8")
        actions = ActionRegistry()
        self.network = Mock(spec=NetworkFinder, find=AsyncMock(return_value=NEW))
        runner = FlowRunner(actions, VariableStore(folder / "variables.json"))
        self.flows = FlowLibrary(FlowStore(folder / "flows"), FlowStore(folder / "templates"), runner, actions)
        actions.add_box(FindDevice(self.network, self.flows.change_box), "network")
        actions.add_box(End(), "logic")
        self.actions = actions
        self.runner = runner
        self.flows.load()
        self.flows.save(self.flows.get("plug"))  # as the toolbox itself writes it
        self.before, self.text = self.flows.get("plug"), self.file.read_text(encoding="utf-8")

    async def _run(self) -> None:
        await self.runner.run(self.flows.get("plug"))

    def _set(self, **params) -> None:
        nodes = tuple(replace(n, params={**n.params, **params}) if n.id == "n1" else n for n in self.before.nodes)
        self.flows.save(replace(self.before, nodes=nodes))
        self.before, self.text = self.flows.get("plug"), self.file.read_text(encoding="utf-8")

    async def test_only_the_address_of_that_box_changes(self) -> None:
        await self._run()
        old, new = self.text.splitlines(), self.file.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(old), len(new))
        changed = [(a, b) for a, b in zip(old, new) if a != b]
        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0][0].count(OLD), 2)  # the field, and the chosen device's note of it
        self.assertEqual(changed[0][0].replace(OLD, NEW), changed[0][1])
        after = self.flows.get("plug")
        self.assertEqual(replace(after, nodes=()), replace(self.before, nodes=()))
        self.assertEqual(after.nodes[1:], self.before.nodes[1:])
        self.assertEqual(replace(after.nodes[0], params={}), replace(self.before.nodes[0], params={}))
        self.assertEqual(FlowStore(self.file.parent).read("plug"), after)

    async def test_the_next_run_asks_the_new_address_and_writes_nothing(self) -> None:
        await self._run()
        stamp = self.file.stat().st_mtime_ns
        await self._run()
        self.assertEqual([c.args[1] for c in self.network.find.await_args_list], [OLD, NEW])
        self.assertEqual(self.file.stat().st_mtime_ns, stamp)

    async def test_two_runs_at_once(self) -> None:
        await asyncio.gather(self._run(), self._run())
        self.assertEqual(self.flows.get("plug").node("n1").params["ip"], NEW)

    async def test_the_file_stays_when_it_is_off_the_same_not_found_or_from_a_variable(self) -> None:
        cases = (({"save_ip": False}, NEW), ({}, OLD), ({}, ""), ({"ip": "${input.plug_nr}0.0.0.9"}, NEW))
        for params, found in cases:
            with self.subTest(params=params, found=found):
                self._set(**{"save_ip": True, "ip": OLD, **params})
                self.network.find.return_value = found
                await self._run()
                self.assertEqual(self.file.read_text(encoding="utf-8"), self.text)

    async def test_a_test_run_of_an_unsaved_box_and_a_box_without_a_flow_change_nothing(self) -> None:
        draft = replace(self.before, nodes=tuple(
            replace(n, params={**n.params, "mac": "aa:bb:cc:00:00:07"}) if n.id == "n1" else n
            for n in self.before.nodes))
        await self.runner.run(draft)
        await self.actions.run("network.find_device", mac=MAC, ip=OLD, save_ip=True)
        self.assertEqual(self.file.read_text(encoding="utf-8"), self.text)

    async def test_a_change_made_outside_the_toolbox_meanwhile_stays(self) -> None:
        self.file.write_text(self.text.replace("Switches a plug", "Changed by hand") + "\n", encoding="utf-8")
        await self.runner.run(self.before)
        self.assertEqual((self.flows.get("plug").description, self.flows.get("plug").node("n1").params["ip"]),
                         ("Changed by hand", NEW))


if __name__ == "__main__":
    unittest.main()
