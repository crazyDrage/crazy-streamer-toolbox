import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.files.file_actions import FileActions


class TestFileActions(unittest.IsolatedAsyncioTestCase):
    async def test_write_append_read_and_hidden_from_the_api(self) -> None:
        actions = ActionRegistry()
        FileActions().add_to(actions)
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "counters" / "lizard_combo.txt")
            await actions.run("file.write_text", path=path, text=12)
            self.assertEqual(await actions.run("file.read_text", path=path), "12")
            await actions.run("file.write_text", path=path, text="13", append=True)
            self.assertEqual(Path(path).read_text(encoding="utf-8"), "12\n13\n")  # a line of its own
            await actions.run("file.write_text", path=path, text="14", append="true")
            self.assertEqual(await actions.run("file.read_text", path=path), "12\n13\n14")
            await actions.run("file.write_text", path=path, text="15", append="false")  # a hand-written flow
            self.assertEqual(await actions.run("file.read_text", path=path), "15")
            new = str(Path(tmp) / "new.txt")
            await actions.run("file.write_text", path=new, text="first", append=True)
            self.assertEqual(Path(new).read_text(encoding="utf-8"), "first\n")
        self.assertEqual([a.name for a in actions.all()], [])

    async def test_read_lines_one_value_per_line(self) -> None:
        """His 12-14: "a different box to read lines from file" (his flow: random line from file)."""
        actions = ActionRegistry()
        FileActions().add_to(actions)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "100_things.txt"
            path.write_bytes("\ufeffpet the lizard\r\n\r\n  say hi to chat  \r\nlast one".encode("utf-8"))
            self.assertEqual(await actions.run("file.read_lines", path=str(path)),
                             ["pet the lizard", "say hi to chat", "last one"])
            self.assertEqual(await actions.run("file.read_lines", path=f" {path} ", skip_empty=False),
                             ["pet the lizard", "", "say hi to chat", "last one"])
            with self.assertRaises(FileNotFoundError):
                await actions.run("file.read_lines", path=str(Path(tmp) / "gone.txt"))

    async def test_files_in_a_folder_all_or_by_name(self) -> None:
        actions = ActionRegistry()
        FileActions().add_to(actions)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("bonk.mp3", "Bonk.PNG", "lizard.jpg", "lizard.mp3", "notes.txt", "deep/meme.jpg"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text("x")
            names = lambda paths: [Path(p).relative_to(root).as_posix() for p in paths]  # noqa: E731
            self.assertEqual(names(await actions.run("file.files_in_folder", folder=tmp)),
                             ["bonk.mp3", "Bonk.PNG", "lizard.jpg", "lizard.mp3", "notes.txt"])  # no folders
            self.assertIn("deep/meme.jpg",
                          names(await actions.run("file.files_in_folder", folder=tmp, sub_folders="true")))
            self.assertEqual(names(await actions.run("file.files_matching", folder=tmp, pattern="*.jpg")),
                             ["lizard.jpg"])
            self.assertEqual(names(await actions.run("file.files_matching", folder=tmp, pattern="lizard.*")),
                             ["lizard.jpg", "lizard.mp3"])
            self.assertEqual(names(await actions.run("file.files_matching", folder=tmp, pattern="*.png, *.jpg",
                                                     sub_folders=True)),
                             ["Bonk.PNG", "lizard.jpg", "deep/meme.jpg"])  # case doesn't count, each once
            self.assertEqual(await actions.run("file.files_matching", folder=tmp, pattern="*.gif"), [])
            with self.assertRaisesRegex(ValueError, "no folder"):
                await actions.run("file.files_in_folder", folder=str(root / "missing"))

    async def test_remove_file_ending(self) -> None:
        actions = ActionRegistry()
        FileActions().add_to(actions)
        self.assertEqual(await actions.run("file.remove_file_ending", file="C:/memes/bonk.mp3"),
                         {"name": "bonk", "path": "C:/memes/bonk"})
        self.assertEqual(await actions.run("file.remove_file_ending", file="C:\\memes\\my.meme.png"),
                         {"name": "my.meme", "path": "C:\\memes\\my.meme"})
        self.assertEqual(await actions.run("file.remove_file_ending", file="lizard"),
                         {"name": "lizard", "path": "lizard"})


if __name__ == "__main__":
    unittest.main()
