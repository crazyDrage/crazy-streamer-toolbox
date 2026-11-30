import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from streamer_toolbox.api.static_router import build_static_router
from streamer_toolbox.core.files.static_folder import StaticFolder


class TestStaticRouter(unittest.TestCase):
    """GET /toolbox/static/<file>: the folder's files as they are; a page from it only ever runs sandboxed."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        root = Path(self._dir.name)
        (root / "static" / "icons").mkdir(parents=True)
        (root / "static" / "icons" / "mod.png").write_bytes(b"\x89PNG")
        (root / "secret.txt").write_text("no", encoding="utf-8")
        app = FastAPI()
        app.include_router(build_static_router(StaticFolder(root / "static")))
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_a_file_is_served(self) -> None:
        answer = self.client.get("/toolbox/static/icons/mod.png")
        self.assertEqual(200, answer.status_code)
        self.assertEqual(b"\x89PNG", answer.content)
        self.assertEqual("image/png", answer.headers["content-type"])
        self.assertEqual("sandbox allow-scripts", answer.headers["content-security-policy"])
        self.assertEqual("nosniff", answer.headers["x-content-type-options"])

    def test_nothing_else(self) -> None:
        for path in ("/toolbox/static/gone.png", "/toolbox/static/..%2Fsecret.txt", "/toolbox/static/icons"):
            with self.subTest(path=path):
                self.assertEqual(404, self.client.get(path).status_code)
