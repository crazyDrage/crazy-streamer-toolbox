import asyncio
import tempfile
import tomllib
import unittest
from pathlib import Path

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.system.boxes.start_program import StartProgram
from streamer_toolbox.core.system.connection_programs import TABLE, ConnectionPrograms
from streamer_toolbox.core.system.program_finder import ProgramFinder
from tests.fakes.fake_connection import FakeConnection


class TestConnectionPrograms(unittest.TestCase):
    """His 11-22: "a flow box which is starting the software, and get set a path of the software in the
    connection". His answers: always just start (no waiting), only by box or button."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        root = Path(self._dir.name)
        self.toml = root / "toolbox.toml"
        self.obs_file = root / "obs-studio" / "obs64.exe"
        self.obs_file.parent.mkdir()
        self.obs_file.write_text("")
        self.obs = FakeConnection()
        self.obs.id, self.obs.title, self.obs.program = "obs", "OBS", ("obs64.exe",)
        twitch = FakeConnection()
        twitch.id, twitch.title = "twitch", "Twitch"  # a web service: nothing to start
        self.running: list[Path] = []
        self.installed: list[Path] = [self.obs_file.parent]
        self.launched: list[Path] = []
        self.looked = 0  # how often the installed programs were looked through
        self.programs = ConnectionPrograms(lambda: [self.obs, twitch], {}, ConfigTableWriter(self.toml),
                                           ProgramFinder(lambda: self.running, self._installed),
                                           self.launched.append)

    def _installed(self) -> list[Path]:
        self.looked += 1
        return self.installed

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _saved(self) -> dict:
        return tomllib.loads(self.toml.read_text(encoding="utf-8")).get(TABLE, {})

    def test_start_never_looks_for_it_only_his_add_or_find_does(self) -> None:
        # his 11-22: "We don't search the software to every connection automatically"
        self.assertEqual({"obs": "OBS"}, self.programs.choices())
        with self.assertRaisesRegex(FileNotFoundError, "OBS: no program path yet. Add it on its tab"):
            self.programs.start("obs")
        self.assertEqual((0, []), (self.looked, self.launched))
        found = self.programs.find("obs")  # Add program path / Find: he pressed it
        self.assertEqual((self.obs_file, 1), (found, self.looked))
        self.programs.set_path("obs", str(found))
        self.assertEqual({"obs": str(self.obs_file)}, self._saved())
        self.assertEqual((True, self.obs_file), self.programs.start("obs"))
        self.running = [self.obs_file]
        self.assertEqual((False, self.obs_file), self.programs.start("obs"))  # it runs: not a second one
        self.assertTrue(self.programs.is_running("obs"))
        self.assertEqual([self.obs_file], self.launched)

    def test_a_path_he_set_wins_and_a_wrong_one_says_so(self) -> None:
        mine = self.obs_file.parent / "copy" / "obs64.exe"
        mine.parent.mkdir()
        mine.write_text("")
        self.programs.set_path("obs", f'  "{mine}" ')
        self.assertEqual(str(mine), self.programs.path("obs"))
        self.assertEqual((True, mine), self.programs.start("obs"))
        self.programs.set_path("obs", str(mine.parent / "gone.exe"))
        with self.assertRaisesRegex(FileNotFoundError, "OBS: there is no program at"):
            self.programs.start("obs")

    def test_not_found_removed_and_not_a_program(self) -> None:
        self.installed = []
        self.assertIsNone(self.programs.find("obs"))
        self.programs.set_path("obs", str(self.obs_file))
        self.programs.set_path("obs", "")  # Remove
        with self.assertRaisesRegex(FileNotFoundError, "no program path yet"):
            self.programs.start("obs")
        with self.assertRaisesRegex(ValueError, "no connection with a program"):
            self.programs.start("twitch")
        self.assertEqual([], self.launched)

    def test_the_box(self) -> None:
        self.programs.set_path("obs", str(self.obs_file))
        box = StartProgram(self.programs)
        self.assertEqual({"obs": "OBS"}, asyncio.run(box.options["program"]()))
        self.assertEqual({"started": True, "path": str(self.obs_file)}, asyncio.run(box.run("obs")))


if __name__ == "__main__":
    unittest.main()
