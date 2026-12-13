import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.any_platform.boxes.send_message import SendMessage
from streamer_toolbox.core.config.config_table_writer import ConfigTableWriter
from streamer_toolbox.core.connections.connection_manager import ConnectionManager
from tests.fakes.fake_connection import FakeConnection


class TestSendMessage(unittest.IsolatedAsyncioTestCase):
    """His 12-10: an Any platform box "send message" with message, platform, send to all (false)."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.sent: list[tuple[str, str, str]] = []
        self.failing: set[str] = set()
        self.actions = ActionRegistry()
        for platform in ("twitch", "youtube"):
            self.actions.add(f"{platform}.send_chat", self._sender(platform))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def _sender(self, platform: str):
        async def send(message: str, account: str = "") -> None:
            if platform in self.failing:
                raise PermissionError("not allowed")
            self.sent.append((platform, message, account))
        return send

    async def _box(self, connected: tuple[str, ...]) -> SendMessage:
        connections = []
        for platform in ("twitch", "youtube"):
            connection = FakeConnection({"url": "good" if platform in connected else "", "enabled": True})
            connection.id = platform
            await connection.start()
            connections.append(connection)
        writer = ConfigTableWriter(Path(self._dir.name) / "toolbox.toml")
        return SendMessage(self.actions, ConnectionManager(connections, writer, paused=lambda connection_id: False))

    async def test_writes_on_the_platform_named(self) -> None:
        """No account from the box: the platform's own "Send chat messages as" decides (his 12-10)."""
        box = await self._box(("twitch", "youtube"))
        self.assertEqual(await box.run("hi", "Twitch"), {"sent_to": ["twitch"]})
        self.assertEqual(self.sent, [("twitch", "hi", "")])

    async def test_send_to_all_writes_on_every_connected_platform(self) -> None:
        box = await self._box(("youtube",))
        self.assertEqual(await box.run("hi", send_to_all=True), {"sent_to": ["youtube"]})
        self.assertEqual(self.sent, [("youtube", "hi", "")])
        with self.assertRaisesRegex(ConnectionError, "no platform"):
            await (await self._box(())).run("hi", send_to_all=True)

    async def test_refuses_an_empty_message_no_platform_and_one_it_can_t_write_to(self) -> None:
        box = await self._box(("twitch",))
        with self.assertRaisesRegex(ValueError, "empty"):
            await box.run("  ", "twitch")
        with self.assertRaisesRegex(ValueError, "pick a platform"):
            await box.run("hi")
        with self.assertRaisesRegex(ValueError, "rumble"):
            await box.run("hi", "rumble")
        self.assertEqual(self.sent, [])

    async def test_one_platform_failing_still_writes_on_the_others_and_says_so(self) -> None:
        box = await self._box(("twitch", "youtube"))
        self.failing = {"twitch"}
        with self.assertRaisesRegex(RuntimeError, r"Twitch: not allowed \(sent to YouTube\)"):
            await box.run("hi", send_to_all=True)
        self.assertEqual(self.sent, [("youtube", "hi", "")])
