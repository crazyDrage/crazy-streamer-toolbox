import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from streamer_toolbox.api.window_router import ROUTE, build_window_router
from streamer_toolbox.gui.services.another_app_window import LOCK, AnotherAppWindow


class TestWindowRouter(unittest.TestCase):
    """His round 96: middle click in the toolbox window opens one more toolbox window, not a browser window."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        root = Path(self._dir.name)
        self.edge = root / "msedge.exe"
        self.edge.write_text("")
        self.profile = root / "app_window"
        self.profile.mkdir()
        self.launched: list[list[str]] = []
        app = FastAPI()
        app.include_router(build_window_router(AnotherAppWindow(self.profile, [self.edge], self.launched.append)))
        self.here = TestClient(app, base_url="http://127.0.0.1:8850", client=("127.0.0.1", 50000))
        self.phone = TestClient(app, base_url="http://192.168.1.5:8850", client=("192.168.1.20", 50000))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_with_the_toolbox_window_open_the_page_opens_in_one_more(self) -> None:
        (self.profile / LOCK).write_text("")
        answer = self.here.post(ROUTE, json={"path": "/flows?edit=a%20b", "width": 900, "height": 100})
        self.assertEqual({"opened": True}, answer.json())
        self.assertEqual([[str(self.edge), "--app=http://127.0.0.1:8850/flows?edit=a%20b", "--window-size=900,300",
                           f"--user-data-dir={self.profile}", "--no-first-run", "--no-default-browser-check"]],
                         self.launched)

    def test_without_it_the_browser_opens_it_its_own_way(self) -> None:
        self.assertEqual({"opened": False}, self.here.post(ROUTE, json={"path": "/live"}).json())
        (self.profile / LOCK).write_text("")
        self.assertEqual({"opened": False}, self.phone.post(ROUTE, json={"path": "/live"}).json())  # not this PC
        self.assertEqual([], self.launched)

    def test_only_a_page_of_this_toolbox_and_only_as_json(self) -> None:
        (self.profile / LOCK).write_text("")
        for path in ("https://example.com", "//example.com/x", "/\\example.com", "flows"):
            with self.subTest(path):
                self.assertEqual(400, self.here.post(ROUTE, json={"path": path}).status_code)
        sneaky = self.here.post(ROUTE, content='{"path": "/live"}', headers={"Content-Type": "text/plain"})
        self.assertIn(sneaky.status_code, (415, 422))  # another website can only send plain text unasked
        self.assertEqual([], self.launched)


if __name__ == "__main__":
    unittest.main()
