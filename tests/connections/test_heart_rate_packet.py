import unittest

from streamer_toolbox.connections.heartrate.heart_rate_packet import HeartRatePacket


class TestHeartRatePacket(unittest.TestCase):
    def test_one_or_two_bytes_and_skin_contact(self) -> None:
        self.assertEqual((72, None), HeartRatePacket.read(bytes([0x00, 72])))
        self.assertEqual((300, None), HeartRatePacket.read(bytes([0x01, 0x2C, 0x01])))
        self.assertEqual((80, True), HeartRatePacket.read(bytes([0x06, 80])))
        self.assertEqual((0, False), HeartRatePacket.read(bytes([0x04, 0])))
        self.assertEqual((65, True), HeartRatePacket.read(bytes([0x16, 65, 0x20, 0x03])))  # with RR intervals

    def test_too_short_is_no_measurement(self) -> None:
        for bad in (b"", bytes([0x00]), bytes([0x01, 0x2C])):
            with self.assertRaises(ValueError):
                HeartRatePacket.read(bad)


if __name__ == "__main__":
    unittest.main()
