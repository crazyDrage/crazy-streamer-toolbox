import os
import unittest
from pathlib import Path

from streamer_toolbox.core.system.program_closer import ProgramCloser


class TestProgramCloser(unittest.TestCase):
    """His 11-22: "can we make a flow to close software, too?"."""

    def setUp(self) -> None:
        self.processes = [(10, Path("C:/obs/obs64.exe")), (11, Path("C:/other/OBS64.EXE")),
                          (12, Path("C:/x/chrome.exe")), (os.getpid(), Path("C:/me/obs64.exe"))]
        self.asked: list[int] = []
        self.ended: list[int] = []
        self.windows = {10, 11}
        self.closer = ProgramCloser(lambda: self.processes, self._ask, self.ended.append)

    def _ask(self, pid: int) -> bool:
        self.asked.append(pid)
        return pid in self.windows

    def test_every_copy_by_its_file_name_never_the_toolbox(self) -> None:
        self.assertEqual([10, 11], self.closer.running(["obs64.exe"]))
        self.assertEqual([], self.closer.running(["vnyan.exe", ""]))

    def test_asked_like_its_x_or_forced(self) -> None:
        self.assertEqual((2, 2), self.closer.close(["obs64.exe"], force=False))
        self.assertEqual(([10, 11], []), (self.asked, self.ended))
        self.assertEqual((2, 2), self.closer.close(["obs64.exe"], force=True))
        self.assertEqual([10, 11], self.ended)

    def test_one_in_the_tray_is_not_counted_and_one_gone_in_between_is_no_error(self) -> None:
        self.windows = {10}
        self.assertEqual((2, 1), self.closer.close(["obs64.exe"], force=False))

        def gone(pid: int) -> None:
            raise ProcessLookupError(pid)

        self.assertEqual((2, 0), ProgramCloser(lambda: self.processes, end=gone).close(["obs64.exe"], force=True))


if __name__ == "__main__":
    unittest.main()
