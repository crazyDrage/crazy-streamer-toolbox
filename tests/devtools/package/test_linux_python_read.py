import io
import unittest
import urllib.error
from unittest import mock

from streamer_toolbox.devtools.package import linux_python


class TestLinuxPythonRead(unittest.TestCase):
    """GitHub's files for the Linux download are tried again after one failed answer (v0.8.0-alpha.3)."""

    def test_one_failed_answer_is_tried_again(self) -> None:
        answers = [urllib.error.URLError("503"), io.BytesIO(b"ok")]

        def urlopen(url, timeout):
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        with mock.patch.object(linux_python.urllib.request, "urlopen", urlopen), \
                mock.patch("builtins.print"):
            self.assertEqual(b"ok", linux_python._read("https://x", wait=0))

    def test_it_gives_up_after_the_last_try(self) -> None:
        tries = []

        def urlopen(url, timeout):
            tries.append(url)
            raise urllib.error.URLError("503")

        with mock.patch.object(linux_python.urllib.request, "urlopen", urlopen), \
                mock.patch("builtins.print"), self.assertRaises(urllib.error.URLError):
            linux_python._read("https://x", tries=3, wait=0)
        self.assertEqual(3, len(tries))


if __name__ == "__main__":
    unittest.main()
