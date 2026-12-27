import unittest

from streamer_toolbox.connections.obs.animation.smooth import Smooth


class TestSmooth(unittest.TestCase):
    def test_every_one_starts_at_0_and_ends_at_1(self) -> None:
        for name in Smooth.CHOICES:
            self.assertEqual(Smooth.at(name, 0), 0.0, name)
            self.assertEqual(Smooth.at(name, 1), 1.0, name)

    def test_shapes(self) -> None:
        self.assertEqual(Smooth.at("steady", 0.25), 0.25)
        self.assertLess(Smooth.at("slow start", 0.5), 0.5)
        self.assertGreater(Smooth.at("slow end", 0.5), 0.5)
        self.assertAlmostEqual(Smooth.at("slow start and end", 0.5), 0.5)
        self.assertGreater(max(Smooth.at("overshoot", t / 100) for t in range(101)), 1.05)  # goes past the end
        self.assertLessEqual(max(Smooth.at("bounce", t / 100) for t in range(101)), 1.0 + 1e-9)  # never past it

    def test_outside_0_to_1_is_held(self) -> None:
        self.assertEqual(Smooth.at("steady", -1), 0.0)
        self.assertEqual(Smooth.at("steady", 2), 1.0)

    def test_unknown_name(self) -> None:
        with self.assertRaisesRegex(ValueError, "use one of"):
            Smooth.at("wobbly", 0.5)


if __name__ == "__main__":
    unittest.main()
