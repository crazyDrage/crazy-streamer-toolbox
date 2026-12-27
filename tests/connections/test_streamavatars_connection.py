import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from streamer_toolbox.api.stream_avatars_router import build_stream_avatars_router
from streamer_toolbox.connections.streamavatars.stream_avatars_folder import StreamAvatarsFolder
from streamer_toolbox.connections.streamavatars_connection import StreamAvatarsConnection
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.connections.secret_file import SecretFile
from streamer_toolbox.core.points.local_point_bank import LocalPointBank
from streamer_toolbox.core.points.point_store import PointStore


class TestStreamAvatarsConnection(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)
        self.store = PointStore(self.folder / "points" / "points.json")
        bank = LocalPointBank(self.store)
        self.now = [100.0]
        self.connection = StreamAvatarsConnection(
            {"enabled": True}, SecretFile(self.folder / "streamavatars_key.txt", "key"), lambda: bank, port=8851,
            folder=StreamAvatarsFolder(self.folder / "home", "win32"), clock=lambda: self.now[0])
        app = FastAPI()
        app.include_router(build_stream_avatars_router(self.connection))
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def ask(self, question: str, key: str | None = None, **data):
        key = self.connection.key() if key is None else key
        return self.client.post(f"/connections/streamavatars/ask?key={key}", json={"question": question, **data})

    def test_the_script_has_the_address_with_its_key_and_what_stream_avatars_needs(self) -> None:
        script = self.connection.script()
        self.assertIn(f"'http://127.0.0.1:8851/connections/streamavatars/ask?key={self.connection.key()}'", script)
        for needed in ("getBalance(viewerId)", "deposit(viewerId, amount)", "withdraw(viewerId, amount)",
                       "fixedAdjustment(viewerId, amount)", "massDeposit(viewerIds, amounts)",
                       "getRichest(howMany)", "script_trigger_type = 'On Connect';", "postWebRequest(ADDRESS",
                       "async('toolboxHello')\n  setupBankController()\n  keepAlive()", "displayName = '-'",
                       "command crazy_streamer_toolbox"):
            self.assertIn(needed, script)
        self.assertNotIn("{{", script)  # the template's braces came out single
        self.assertNotIn("app.", script)  # Stream Avatars has no global app (getApp()); the script needs none

    async def test_the_status_is_green_while_the_script_says_hello(self) -> None:
        await self.connection.start()
        self.assertEqual(self.connection.status.state, ConnectionState.CONNECTING)
        self.assertEqual(self.ask("hello").json(), {"hello": True})
        self.assertEqual(self.connection.status.state, ConnectionState.CONNECTED)
        self.now[0] += 29
        await self.connection.keep_alive()
        self.assertEqual(self.connection.status.state, ConnectionState.CONNECTED)
        self.now[0] += 2  # 31 s without a hello: Stream Avatars closed
        await self.connection.keep_alive()
        self.assertEqual(self.connection.status.state, ConnectionState.CONNECTING)

    def test_a_shop_buy_spends_the_toolbox_points(self) -> None:
        self.store.add("VexFan", 30, "twitch", "70349853")
        kit = {"id": "70349853", "name": "VexFan", "platform": "Twitch"}
        self.assertEqual(self.ask("balance", viewer=kit).json(), {"balance": 30})
        self.assertEqual(self.ask("withdraw", viewer=kit, amount=20).json(), {"ok": True, "balance": 10})
        self.assertEqual(self.ask("withdraw", viewer=kit, amount=20).json(), {"ok": False, "balance": 10})
        self.assertEqual(self.ask("deposit", viewer=kit, amount=5).json(), {"balance": 15})
        self.assertEqual(self.ask("set", viewer=kit, amount=100).json(), {"balance": 100})
        self.assertIn("error", self.ask("steal").json())
        self.assertEqual(self.client.post(f"/connections/streamavatars/ask?key={self.connection.key()}",
                                          content=b"not json").json(), {"error": "not JSON"})
        self.assertEqual(self.store.get("vexfan"), 100)

    def test_a_viewer_stream_avatars_forgot_is_found_by_id_and_keeps_its_name(self) -> None:
        self.store.add("VexFan", 30, "twitch", "70349853")
        self.assertEqual(self.ask("deposit", amount=1, viewer={"id": "70349853", "name": "", "platform": ""}).json(),
                         {"balance": 31})
        self.assertEqual(self.store.top(1)[0]["user"], "VexFan")

    def test_youtube_ids_carry_a_letter_and_mass_deposit_and_the_richest(self) -> None:
        viewers = {"1": {"id": "1", "name": "Kit", "platform": "twitch"},  # a Lua array as an object
                   "2": {"id": "YUC123", "name": "Ann", "platform": ""}}
        self.assertEqual(self.ask("mass", viewers=viewers, amounts=[3, 7]).json(), {"count": 2})
        self.assertEqual(self.ask("richest", count=1).json(), {"richest": [{"displayName": "Ann", "points": 7}]})
        self.assertEqual(self.store.get("Ann", "youtube", "UC123"), 7)

    def test_a_wrong_key_or_switched_off_is_refused(self) -> None:
        self.connection.key()
        self.assertEqual(self.ask("hello", key="wrong").status_code, 403)
        self.assertEqual(self.ask("hello", key="").status_code, 403)
        old = self.connection.key()
        self.connection.new_key()
        self.assertEqual(self.ask("hello", key=old).status_code, 403)
        self.connection.configure({"enabled": False})
        self.assertEqual(self.ask("hello").status_code, 403)
        self.assertIn("switched off", self.connection.refusal(self.connection.key()))

    def test_the_script_goes_into_stream_avatars_own_folder_with_its_settings_file(self) -> None:
        scripts = self.folder / "home" / "AppData" / "LocalLow" / "ClonzeWork" / "Streaming Avatars" / "data" / "scripts"
        with self.assertRaises(ValueError):
            self.connection.add_script()  # Stream Avatars never ran here: nothing is made
        self.assertFalse((self.folder / "home").exists())
        scripts.mkdir(parents=True)
        self.assertTrue(self.connection.ours())  # nothing there yet
        written = self.connection.add_script()
        made = scripts / "crazy_streamer_toolbox"
        self.assertEqual(written, made / "crazy_streamer_toolbox.lua")
        self.assertEqual(written.read_text(encoding="utf-8"), self.connection.script())
        self.assertEqual((made / "crazy_streamer_toolbox_settings.json").read_text(encoding="utf-8"), "{}")
        (made / "crazy_streamer_toolbox_settings.json").write_text('{"kept": 1}', encoding="utf-8")
        written.write_text("return function()\nlog('hello world');\nend", encoding="utf-8")  # Create Script's
        self.assertFalse(self.connection.ours())  # the tab asks before replacing it
        self.connection.add_script()
        self.assertTrue(self.connection.ours())
        self.assertEqual((made / "crazy_streamer_toolbox_settings.json").read_text(encoding="utf-8"), '{"kept": 1}')

    def test_on_linux_the_folder_is_in_protons_prefix_found_by_the_program_path(self) -> None:
        folder = StreamAvatarsFolder(Path("/home/me"), "linux")
        self.assertIsNone(folder.scripts(""))
        self.assertIsNone(folder.scripts("/opt/StreamAvatars.exe"))  # not under steamapps: unknown
        self.assertEqual(folder.scripts("/home/me/.steam/steam/steamapps/common/Stream Avatars/StreamAvatars.exe"),
                         Path("/home/me/.steam/steam/steamapps/compatdata/665300/pfx/drive_c/users/steamuser/AppData"
                              "/LocalLow/ClonzeWork/Streaming Avatars/data/scripts"))
        self.assertEqual(StreamAvatarsFolder(Path("C:/Users/you"), "win32").scripts(),
                         Path("C:/Users/you/AppData/LocalLow/ClonzeWork/Streaming Avatars/data/scripts"))


if __name__ == "__main__":
    unittest.main()
