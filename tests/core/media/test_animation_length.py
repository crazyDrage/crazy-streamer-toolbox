import tempfile
import unittest
from pathlib import Path

from PIL import Image

from streamer_toolbox.core.media.animation_length import AnimationLength


class TestAnimationLength(unittest.TestCase):
    """His 12-12: OBS played lurk_animation's APNG with the wrong length; the file says how long it is."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def animation(self, name: str, durations: list[int], **extra) -> Path:
        frames = [Image.new("RGBA", (8, 8), (40 * n, 0, 0, 255)) for n in range(len(durations))]
        path = self.folder / name
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations, loop=0, **extra)
        return path

    def test_an_apng_is_its_frame_delays_together(self) -> None:
        path = self.animation("a.png", [860, 70, 70, 1850])
        self.assertAlmostEqual(2.85, AnimationLength.seconds(path), places=2)

    def test_a_gif_and_an_animated_webp(self) -> None:
        self.assertAlmostEqual(0.9, AnimationLength.seconds(self.animation("a.gif", [200, 300, 400])), places=2)
        self.assertAlmostEqual(0.9, AnimationLength.seconds(self.animation("a.webp", [200, 300, 400])), places=2)

    def test_a_still_picture_or_no_file_has_none(self) -> None:
        still = self.folder / "still.png"
        Image.new("RGB", (8, 8)).save(still)
        self.assertIsNone(AnimationLength.seconds(still))
        self.assertIsNone(AnimationLength.seconds(self.folder / "gone.png"))
        (self.folder / "video.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42")
        self.assertIsNone(AnimationLength.seconds(self.folder / "video.mp4"))


if __name__ == "__main__":
    unittest.main()
