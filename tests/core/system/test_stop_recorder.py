import asyncio
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.system.stop_recorder import NAME, StopRecorder


class TestStopRecorder(unittest.IsolatedAsyncioTestCase):
    """His 12-12: "check why the toolbox doesn't stop"; a stop that hangs leaves where it waits."""

    async def test_a_stop_that_hangs_leaves_its_threads_and_waiting_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            recorder = StopRecorder(Path(tmp), after=0.2)
            stuck = asyncio.create_task(asyncio.sleep(30), name="stuck-stop-step")
            recorder.stopping(asyncio.get_running_loop())
            await asyncio.sleep(0.6)
            recorder.ended()
            text = (Path(tmp) / NAME).read_text(encoding="utf-8")
            stuck.cancel()
        self.assertIn("Threads:", text)
        self.assertIn("Tasks still waiting:", text)
        self.assertIn("stuck-stop-step", text)

    async def test_a_stop_in_time_leaves_no_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            recorder = StopRecorder(Path(tmp), after=5)
            recorder.stopping(asyncio.get_running_loop())
            recorder.ended()
            self.assertFalse((Path(tmp) / NAME).exists())


if __name__ == "__main__":
    unittest.main()
