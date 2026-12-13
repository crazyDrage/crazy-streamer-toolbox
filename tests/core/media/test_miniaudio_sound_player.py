import unittest
from unittest import mock

from streamer_toolbox.core.media import miniaudio_sound_player
from streamer_toolbox.core.media.miniaudio_sound_player import CHANNELS, RATE, MiniaudioSoundPlayer, tone


class TestMiniaudioOutputChoice(unittest.TestCase):
    """His 12-12: sounds go to the output picked in Settings → Sound, found by its name (no real sound here)."""

    def setUp(self) -> None:
        self.outputs = [{"name": "Speakers", "id": "id-speakers"}, {"name": "SFX", "id": "id-sfx"}]
        self.lookups = 0

        def devices():
            self.lookups += 1
            found = mock.Mock()
            found.get_playbacks.return_value = list(self.outputs)
            return found

        patcher = mock.patch.object(miniaudio_sound_player.miniaudio, "Devices", side_effect=devices)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.chosen = ""
        self.player = MiniaudioSoundPlayer(lambda: self.chosen)

    def test_empty_is_the_system_default_without_looking(self) -> None:
        self.assertIsNone(self.player._device_id())
        self.assertEqual(self.lookups, 0)

    def test_the_chosen_name_is_looked_up_once_then_remembered(self) -> None:
        self.chosen = "SFX"
        self.assertEqual(self.player._device_id(), "id-sfx")
        self.assertEqual(self.player._device_id(), "id-sfx")
        self.assertEqual(self.lookups, 1)
        self.chosen = "Speakers"  # another choice in Settings: looked up again
        self.assertEqual(self.player._device_id(), "id-speakers")
        self.assertEqual(self.lookups, 2)

    def test_an_output_that_isnt_there_plays_on_the_default_and_says_so_once(self) -> None:
        self.chosen = "Headphones (off)"
        with self.assertLogs(miniaudio_sound_player.log, "WARNING") as said:
            self.assertIsNone(self.player._device_id())
            self.assertIsNone(self.player._device_id())
        self.assertEqual(len(said.records), 1)
        self.assertIn("Headphones (off)", said.output[0])

    def test_the_test_tone_is_stereo_and_fades_in(self) -> None:
        samples = tone(660, 0.4, 0.25)
        self.assertEqual(len(samples), int(RATE * 0.4) * CHANNELS)
        self.assertEqual(samples[0], 0)
        self.assertLessEqual(max(samples), int(32767 * 0.25))


if __name__ == "__main__":
    unittest.main()
