import sys
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.media.sound_actions import SoundActions
from streamer_toolbox.core.media.windows_system_sounds import WindowsSystemSounds
from tests.fakes.fake_sound_player import FakeSoundPlayer
from tests.fakes.fake_system_sounds import FakeSystemSounds


class TestPlaySystemSound(unittest.IsolatedAsyncioTestCase):
    """His 12-13: "can we get a alert sound of the OS? Like windows alert sound"."""

    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ding = Path(self._tmp.name) / "Windows Background.wav"
        self.ding.write_bytes(b"")
        self.player = FakeSoundPlayer()
        self.actions = ActionRegistry()
        SoundActions(self.player, None, FakeSystemSounds({
            "SystemExclamation": self.ding, ".Default": self.ding, "MailBeep": self.ding,
            "SystemHand": Path(self._tmp.name) / "gone.wav"})).add_to(self.actions)

    async def test_by_the_name_windows_shows_on_the_toolbox_output(self) -> None:
        self.assertEqual(await self.actions.run("sound.system", sound="exclamation", volume="0.5", wait=True), 1.5)
        self.assertEqual(self.player.played, [(self.ding, 0.5, True)])
        self.assertIn("Critical Stop", await self.actions.get("sound.system").options["sound"]())

    async def test_empty_is_the_default_beep_and_an_event_name_works(self) -> None:
        await self.actions.run("sound.system", sound="")
        await self.actions.run("sound.system", sound="MailBeep")
        self.assertEqual(len(self.player.played), 2)

    async def test_none_set_or_missing_file_says_so(self) -> None:
        with self.assertRaisesRegex(ValueError, "no sound is set for 'Question'"):
            await self.actions.run("sound.system", sound="Question")
        with self.assertRaisesRegex(FileNotFoundError, "'Critical Stop' is missing"):
            await self.actions.run("sound.system", sound="Critical Stop")
        self.assertEqual(self.player.played, [])

    def test_without_system_sounds_there_is_no_box(self) -> None:
        actions = ActionRegistry()
        SoundActions(FakeSoundPlayer()).add_to(actions)
        self.assertNotIn("sound.system", actions)

    @unittest.skipUnless(sys.platform == "win32", "Windows' sound scheme")
    def test_windows_reads_the_sound_scheme(self) -> None:
        sounds = WindowsSystemSounds()
        self.assertIsNone(sounds.file("NoSuchEvent_toolbox"))
        found = sounds.file(".Default")
        if found is not None:  # a PC with the "No Sounds" scheme has none
            self.assertTrue(found.is_absolute())
            self.assertNotIn("%", str(found))


if __name__ == "__main__":
    unittest.main()
