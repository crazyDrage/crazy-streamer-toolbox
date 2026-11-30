import unittest

from streamer_toolbox.connections.websocket.ipv4_local import ipv4_local


class TestIpv4Local(unittest.TestCase):
    def test_localhost_becomes_127_0_0_1(self) -> None:
        self.assertEqual(ipv4_local("ws://localhost:19190"), "ws://127.0.0.1:19190")
        self.assertEqual(ipv4_local("ws://localhost:19190/path?x=1"), "ws://127.0.0.1:19190/path?x=1")
        self.assertEqual(ipv4_local("ws://localhost"), "ws://127.0.0.1")

    def test_any_other_address_stays(self) -> None:
        for url in ("ws://127.0.0.1:19190", "ws://192.168.1.20:19190", "ws://[::1]:19190", "wss://example.com/x"):
            self.assertEqual(ipv4_local(url), url)


if __name__ == "__main__":
    unittest.main()
