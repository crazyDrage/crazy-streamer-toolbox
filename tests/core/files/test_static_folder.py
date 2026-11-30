import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.files.static_folder import StaticFolder


class TestStaticFolder(unittest.TestCase):
    """His 11-30: "a folder for static resources": its files and subfolders, nothing outside, nothing hidden."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        root = Path(self._dir.name)
        self.static = StaticFolder(root / "static")
        (root / "static" / "icons").mkdir(parents=True)
        (root / "static" / "icons" / "mod big.png").write_bytes(b"png")
        (root / "static" / "sound.mp3").write_bytes(b"mp3")
        (root / "static" / ".git").mkdir()
        (root / "static" / ".git" / "config").write_text("x", encoding="utf-8")
        (root / "static" / ".secret.png").write_bytes(b"x")
        (root / "toolbox.toml").write_text("token", encoding="utf-8")

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_its_files_with_their_addresses(self) -> None:
        self.assertEqual(["icons/mod big.png", "sound.mp3"], self.static.files())
        self.assertEqual("/toolbox/static/icons/mod%20big.png", self.static.address("icons/mod big.png"))
        self.assertEqual(b"png", self.static.file("icons/mod big.png").read_bytes())

    def test_nothing_outside_and_nothing_hidden(self) -> None:
        for path in ("../toolbox.toml", "icons/../../toolbox.toml", r"..\toolbox.toml", ".secret.png",
                     ".git/config", "icons", "", "gone.png", "C:/Windows/win.ini"):
            with self.subTest(path=path):
                self.assertIsNone(self.static.file(path))

    def test_an_upload_is_kept_under_its_name_and_can_go(self) -> None:
        self.assertEqual("mod_.png", self.static.add(r"C:\fake\mod?.png", b"new"))
        self.assertEqual(b"new", self.static.file("mod_.png").read_bytes())
        self.static.remove("mod_.png")
        self.assertIsNone(self.static.file("mod_.png"))
        with self.assertRaises(ValueError):
            self.static.add("..", b"x")
