import unittest

from streamer_toolbox.core.network.linux_neighbors import LinuxNeighbors
from streamer_toolbox.core.network.mac_address import clean_mac
from streamer_toolbox.core.network.own_networks import pick_networks
from streamer_toolbox.core.network.windows_neighbors import WindowsNeighbors


class TestNeighbors(unittest.TestCase):
    def test_mac_addresses_however_they_are_written(self) -> None:
        for text in ("AA-BB-CC-00-00-01", "aa:bb:cc:00:00:01", " AABB.CC00.0001 ", "aabbcc000001"):
            self.assertEqual(clean_mac(text), "aa:bb:cc:00:00:01")

    def test_windows_list_in_any_language(self) -> None:
        text = ("\r\nSchnittstelle: 10.0.0.2 --- 0x9\r\n  Internetadresse       Physische Adresse     Typ\r\n"
                "  10.0.0.1              aa-bb-cc-00-00-01     dynamisch\r\n")
        self.assertEqual(WindowsNeighbors.parse(text), {"10.0.0.1": "aa:bb:cc:00:00:01"})

    def test_linux_list(self) -> None:
        text = ("10.0.0.1 dev eth0 lladdr aa:bb:cc:00:00:01 router REACHABLE\n10.0.0.7 dev eth0 FAILED\n"
                "10.0.0.8 dev wlan0 lladdr aa:bb:cc:00:00:02 STALE\n")
        self.assertEqual(LinuxNeighbors.parse(text), {"10.0.0.1": ("aa:bb:cc:00:00:01", "REACHABLE"),
                                                      "10.0.0.8": ("aa:bb:cc:00:00:02", "STALE")})

    def test_only_private_networks_and_not_a_huge_one(self) -> None:
        networks = pick_networks([("192.168.1.5", 24), ("127.0.0.1", 8), ("169.254.1.1", 16), ("8.8.8.8", 24),
                                  ("10.1.2.3", 8), ("10.7.0.2", 32), ("192.168.1.6", 24)])
        self.assertEqual([str(n) for n in networks], ["192.168.1.0/24", "10.1.2.0/24"])


if __name__ == "__main__":
    unittest.main()
