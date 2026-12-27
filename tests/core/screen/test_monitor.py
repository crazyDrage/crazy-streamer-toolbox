import unittest

from streamer_toolbox.core.screen.monitor import Monitor


class MonitorTest(unittest.TestCase):
    def test_label_names_the_main_one(self):
        self.assertEqual(Monitor("a", 0, 0, 2560, 1440, True).label(1), "1: 2560 × 1440 (main)")
        self.assertEqual(Monitor("b", -1920, 0, 1920, 1080).label(2), "2: 1920 × 1080")

    def test_rect(self):
        self.assertEqual(Monitor("b", -1920, 357, 1920, 1080).rect(), (-1920, 357, 1920, 1080))


if __name__ == "__main__":
    unittest.main()
