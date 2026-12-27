import sys
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.screen_window.subprocess_helper import SubprocessHelper

ECHO = "import sys\nfor line in sys.stdin:\n    print('got', line.strip(), flush=True)\nprint('end', flush=True)\n"


class SubprocessHelperTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.log = Path(self.folder.name) / "screen_window.log"

    def tearDown(self):
        self.folder.cleanup()

    def test_lines_reach_it_and_stop_ends_it(self):
        helper = SubprocessHelper([sys.executable, "-c", ECHO], self.log)
        self.assertFalse(helper.send("x"))
        helper.start()
        helper.start()  # still the one
        self.assertTrue(helper.running())
        self.assertTrue(helper.send('{"a": 1}'))
        helper.stop()
        self.assertFalse(helper.running())
        text = self.log.read_text(encoding="utf-8")
        self.assertIn('got {"a": 1}', text)
        self.assertIn("end", text)  # it read the end of its input

    def test_a_program_that_is_not_there(self):
        helper = SubprocessHelper([str(Path(self.folder.name) / "nothing.exe")], self.log)
        with self.assertLogs(level="WARNING"):
            helper.start()
        self.assertFalse(helper.running())


if __name__ == "__main__":
    unittest.main()
