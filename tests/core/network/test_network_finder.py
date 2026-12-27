import unittest
from ipaddress import IPv4Network

from streamer_toolbox.core.network.network_device import NetworkDevice
from streamer_toolbox.core.network.network_finder import NetworkFinder
from tests.fakes.fake_neighbor_table import FakeNeighborTable

LAMP, BOARD = "aa:bb:cc:00:00:01", "aa:bb:cc:00:00:02"


def finder(table: FakeNeighborTable) -> NetworkFinder:
    return NetworkFinder(table, lambda: [IPv4Network("10.0.0.0/28"), IPv4Network("172.16.0.0/30")], table.wake,
                         lambda ip: "lamp" if ip == "10.0.0.9" else "", answers=0)


class TestNetworkFinder(unittest.IsolatedAsyncioTestCase):
    async def test_every_device_that_answers_by_address(self) -> None:
        table = FakeNeighborTable({"10.0.0.3": BOARD,  # it left: the list still has it
                                   "10.0.0.15": "ff:ff:ff:ff:ff:ff", "224.0.0.22": "01:00:5e:00:00:16"},
                                  {"10.0.0.10": BOARD, "10.0.0.9": LAMP, "10.9.9.9": "aa:bb:cc:00:00:03"})
        found = await finder(table).devices()
        self.assertEqual(found, [NetworkDevice("10.0.0.9", LAMP, "lamp"), NetworkDevice("10.0.0.10", BOARD)])
        self.assertEqual((len(table.woken), table.woken[0], table.woken[-1]), (16, "10.0.0.1", "172.16.0.2"))

    async def test_only_its_own_address_is_asked_while_it_is_there(self) -> None:
        table = FakeNeighborTable({}, {"10.0.0.9": LAMP})
        for _ in range(3):
            self.assertEqual(await finder(table).find("AA-BB-CC-00-00-01", "10.0.0.9"), "10.0.0.9")
        self.assertEqual(table.asked, [["10.0.0.9"]] * 3)

    async def test_the_whole_network_once_when_another_device_has_its_address(self) -> None:
        table = FakeNeighborTable({}, {"10.0.0.9": BOARD, "10.0.0.12": LAMP})
        network = finder(table)
        self.assertEqual(await network.find(LAMP, "10.0.0.9"), "10.0.0.12")
        self.assertEqual([len(ips) for ips in table.asked], [1, 14])
        self.assertEqual(await network.find(LAMP, "10.0.0.9"), "10.0.0.12")  # the box still has the old address
        self.assertEqual(table.asked[2:], [["10.0.0.12", "10.0.0.9"]])

    async def test_not_there_is_searched_twice_then_not_again_for_a_while(self) -> None:
        table = FakeNeighborTable({}, {})
        network = finder(table)
        self.assertEqual(await network.find(LAMP, "10.0.0.9"), "")
        self.assertEqual([len(ips) for ips in table.asked], [1, 14, 14])
        self.assertEqual(await network.find(LAMP, "10.0.0.9"), "")
        self.assertEqual([len(ips) for ips in table.asked], [1, 14, 14, 1])
        table.real = {"10.0.0.9": LAMP}  # switched on again
        self.assertEqual(await network.find(LAMP, "10.0.0.9"), "10.0.0.9")

    async def test_too_little_time_does_not_count_as_searched(self) -> None:
        table = FakeNeighborTable({}, {})
        network = finder(table)
        self.assertEqual(await network.find(LAMP, "10.0.0.9", seconds=1), "")
        table.real = {"10.0.0.12": LAMP}
        self.assertEqual(await network.find(LAMP, "10.0.0.9"), "10.0.0.12")

    async def test_a_wrong_mac_and_the_mac_of_an_address(self) -> None:
        table = FakeNeighborTable({}, {"10.0.0.9": LAMP})
        with self.assertRaisesRegex(ValueError, "not a MAC address"):
            await finder(table).find("10.0.0.9")
        self.assertEqual((await finder(table).mac_of("10.0.0.9"), await finder(table).mac_of("10.0.0.8")), (LAMP, ""))


if __name__ == "__main__":
    unittest.main()
