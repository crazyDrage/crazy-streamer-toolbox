import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.system.boxes.close_program import CloseProgram
from streamer_toolbox.core.system.connection_programs import ConnectionPrograms
from streamer_toolbox.core.system.program_closer import ProgramCloser
from streamer_toolbox.core.system.program_finder import ProgramFinder
from tests.fakes.fake_connection import FakeConnection


class TestCloseProgram(unittest.IsolatedAsyncioTestCase):
    """His 11-22: "can we make a flow to close software, too?"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        obs = FakeConnection()
        obs.id, obs.title, obs.program = "obs", "OBS", ("obs64.exe",)
        self.programs = ConnectionPrograms(lambda: [obs], {}, ConfigTableWriter(Path(self._dir.name) / "t.toml"),
                                           ProgramFinder(lambda: [], lambda: []), lambda program: None)
        self.processes: list[tuple[int, Path]] = []
        self.has_window = True
        self.closes_itself = True
        self.ended: list[int] = []
        self.box = CloseProgram(self.programs, ProgramCloser(lambda: self.processes, self._ask, self._end), look=0.01)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _ask(self, pid: int) -> bool:
        if self.has_window and self.closes_itself:
            self.processes = []
        return self.has_window

    def _end(self, pid: int) -> None:
        self.ended.append(pid)
        self.processes = []

    async def test_not_running_goes_on_at_once(self) -> None:
        self.assertEqual({"was_running": False, "closed": True}, await self.box.run("obs"))

    async def test_asked_and_gone(self) -> None:
        self.processes = [(7, Path("C:/obs/obs64.exe"))]
        self.assertEqual({"was_running": True, "closed": True}, await self.box.run("obs"))
        self.assertEqual([], self.ended)

    async def test_it_asks_first_and_the_time_runs_out(self) -> None:
        self.processes = [(7, Path("C:/obs/obs64.exe"))]
        self.closes_itself = False  # OBS: "you are streaming, close anyway?"
        self.assertEqual({"was_running": True, "closed": False}, await self.box.run("obs", seconds=0.05))
        self.assertEqual({"was_running": True, "closed": False}, await self.box.run("obs", seconds=0))

    async def test_in_the_tray_says_force_and_force_ends_it(self) -> None:
        self.processes = [(7, Path("C:/obs/obs64.exe"))]
        self.has_window = False
        with self.assertRaisesRegex(ValueError, "OBS runs but has no open window .* Switch on Force"):
            await self.box.run("obs")
        self.assertEqual({"was_running": True, "closed": True}, await self.box.run("obs", force=True))
        self.assertEqual([7], self.ended)

    async def test_the_path_he_set_counts_too(self) -> None:
        self.programs.set_path("obs", "D:/portable/obs-portable.exe")
        self.processes = [(8, Path("D:/portable/obs-portable.exe"))]
        self.assertEqual({"was_running": True, "closed": True}, await self.box.run("obs", force=True))

    async def test_the_box(self) -> None:
        self.assertEqual({"obs": "OBS"}, await self.box.options["program"]())
        with self.assertRaisesRegex(ValueError, "no connection with a program is called 'twitch'"):
            await self.box.run("twitch")


if __name__ == "__main__":
    unittest.main()
