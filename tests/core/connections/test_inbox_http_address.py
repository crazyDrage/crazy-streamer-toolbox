import unittest

from streamer_toolbox.core.connections.inbox_address import inbox_http_address


class TestInboxHttpAddress(unittest.TestCase):
    def test_the_web_address_a_device_calls(self) -> None:
        self.assertEqual(inbox_http_address("http://192.168.1.20:8850/", "shelly", "a1b2 btn_on", "k"),
                         "http://192.168.1.20:8850/connections/shelly/in/a1b2%20btn_on?key=k")
        self.assertEqual(inbox_http_address("http://x:1", "shelly", " ", "k"),
                         "http://x:1/connections/shelly/in/default?key=k")


if __name__ == "__main__":
    unittest.main()
