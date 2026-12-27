import unittest
from unittest.mock import AsyncMock, Mock

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.network.boxes.find_device import FindDevice
from streamer_toolbox.core.network.network_device import NetworkDevice
from streamer_toolbox.core.network.network_finder import NetworkFinder
from streamer_toolbox.gui.components.flow_editor.device_input import DeviceInput

MAC = "aa:bb:cc:00:00:01"


class TestFindDevice(unittest.IsolatedAsyncioTestCase):
    async def _run(self, network: Mock, **fields) -> list:
        return [step async for step in await FindDevice(network).run(**fields)]

    async def test_found_and_not_found(self) -> None:
        network = Mock(spec=NetworkFinder, find=AsyncMock(side_effect=["10.0.0.12", ""]))
        saved = {"mac": "AA-BB-CC-00-00-01", "ip": "10.0.0.9", "seconds": 5}
        self.assertEqual(await self._run(network, **saved), [("found", {"ip": "10.0.0.12", "mac": MAC})])
        network.find.assert_awaited_with(MAC, "10.0.0.9", 5.0)
        self.assertEqual(await self._run(network, **saved), [("not_found", {"ip": "", "mac": MAC})])

    async def test_only_an_ip_gives_the_mac_and_nothing_is_refused(self) -> None:
        network = Mock(spec=NetworkFinder, mac_of=AsyncMock(side_effect=[MAC, ""]))
        self.assertEqual(await self._run(network, ip="10.0.0.9"), [("found", {"ip": "10.0.0.9", "mac": MAC})])
        self.assertEqual(await self._run(network, ip="10.0.0.9"), [("not_found", {"ip": "", "mac": ""})])
        with self.assertRaisesRegex(ValueError, "no device chosen"):
            await self._run(network)
        with self.assertRaisesRegex(ValueError, "not an IP address"):
            await self._run(network, ip="http://10.0.0.9")

    def test_choosing_a_device_fills_in_both_addresses_but_leaves_a_wire(self) -> None:
        actions = ActionRegistry()
        actions.add_box(FindDevice(Mock(spec=NetworkFinder)), "network")
        action = actions.get("network.find_device")
        for ip, wanted in (("10.0.0.7", "10.0.0.9"), ("${box.n3.ip}", "${box.n3.ip}")):
            params = {"mac": "typed by hand", "ip": ip}

            def changed(value, params=params) -> None:
                params.update(action.filled(params, "device", value))

            DeviceInput("", "", actions, Mock(), changed, params).choose(NetworkDevice("10.0.0.9", MAC, "lamp"))
            self.assertEqual((params["mac"], params["ip"]), (MAC, wanted))
            self.assertEqual(DeviceInput.text(params["device"]), "lamp")


if __name__ == "__main__":
    unittest.main()
