import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.gui.components.path_browser import PathBrowser


class TestPathBrowser(unittest.TestCase):
    """His 12-26: "the text field for plugin folder needs a file/folder selection"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.base = Path(self._dir.name)
        for folder in ("b_folder", "A_folder", ".git"):
            (self.base / folder).mkdir()
        for file in ("shelly.zip", "notes.txt", "Other.ZIP"):
            (self.base / file).write_text("x", encoding="utf-8")

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_folders_first_then_the_files_that_can_be_picked(self) -> None:
        entries, more = PathBrowser("x", (".zip",))._entries(self.base)
        self.assertEqual([("A_folder", True), ("b_folder", True), ("Other.ZIP", False), ("shelly.zip", False)],
                         [(path.name, folder) for path, folder in entries])
        self.assertFalse(more)
        self.assertEqual(["A_folder", "b_folder"], [p.name for p, _ in PathBrowser("x")._entries(self.base)[0]])

    def test_it_starts_at_the_nearest_folder_that_is_there(self) -> None:
        self.assertEqual(self.base / "A_folder", PathBrowser._start(f'"{self.base / "A_folder"}"'))
        self.assertEqual(self.base, PathBrowser._start(str(self.base / "shelly.zip")))
        self.assertEqual(self.base, PathBrowser._start(str(self.base / "gone" / "deeper")))
        self.assertEqual(Path.home(), PathBrowser._start(""))

    def test_up_ends_at_the_list_of_drives(self) -> None:
        self.assertEqual(self.base, PathBrowser._up(self.base / "A_folder"))
        top = Path(self.base.anchor)
        self.assertIsNone(PathBrowser._up(top))
        self.assertIn(top, PathBrowser.drives())
        self.assertEqual(PathBrowser.drives(), [path for path, _ in PathBrowser("x")._entries(None)[0]])


if __name__ == "__main__":
    unittest.main()
