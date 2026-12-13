import array
import asyncio
import logging
import math
from collections.abc import Callable
from pathlib import Path

import miniaudio

from streamer_toolbox.core.interfaces.sound_player import SoundPlayer

RATE, CHANNELS = 48000, 2
TONE = (660, 0.4, 0.25)  # Settings → Sound: Test (hertz, seconds, volume)
log = logging.getLogger(__name__)


class MiniaudioSoundPlayer(SoundPlayer):
    """SoundPlayer with miniaudio: decodes the whole file (ogg, mp3, wav, flac; alert sounds are short), scales
    it to the volume, and gives each sound its own playback device so sounds can overlap.

    `output` gives the chosen output's name (SoundOutput, asked at each sound, so a change counts at once); empty,
    or an output that isn't there now (Wave Link closed, a headset off), plays on the system's default, and the
    log says so once per name."""

    def __init__(self, output: Callable[[], str] = lambda: "") -> None:
        self._playing: set[miniaudio.PlaybackDevice] = set()
        self._output = output
        self._missing = ""  # the chosen output last not found (told once)
        self._known: tuple[str, object] | None = None  # (name, id): the lookup takes ~66 ms, not before every sound

    async def play(self, path: Path, volume: float = 1.0, wait: bool = False) -> float:
        return await self._start(await asyncio.to_thread(decode, path, volume), wait)

    async def outputs(self) -> list[str]:
        return [d["name"] for d in await asyncio.to_thread(lambda: miniaudio.Devices().get_playbacks())]

    async def test(self) -> float:
        return await self._start(tone(*TONE), wait=False)

    async def _start(self, samples: array.array, wait: bool) -> float:
        seconds = len(samples) / CHANNELS / RATE
        try:
            device = self._device(await asyncio.to_thread(self._device_id))
        except miniaudio.MiniaudioError:  # the output it knew is gone (unplugged): look again
            self._known = None
            device = self._device(await asyncio.to_thread(self._device_id))
        stream = _chunks(samples)
        next(stream)
        device.start(stream)
        self._playing.add(device)
        task = asyncio.get_running_loop().create_task(self._close_after(device, seconds + 0.3))
        if wait:
            await task
        return seconds

    @staticmethod
    def _device(device_id) -> miniaudio.PlaybackDevice:
        return miniaudio.PlaybackDevice(nchannels=CHANNELS, sample_rate=RATE, app_name="streamer-toolbox",
                                        device_id=device_id)

    def _device_id(self):
        """The chosen output's id, or None (the system's default)."""
        name = self._output()
        if not name:
            return None
        if self._known is not None and self._known[0] == name:
            return self._known[1]
        for device in miniaudio.Devices().get_playbacks():
            if device["name"] == name:
                self._missing = ""
                self._known = (name, device["id"])
                return device["id"]
        if self._missing != name:
            self._missing = name
            log.warning("sound output %r isn't there now: playing on the system's default", name)
        return None

    async def stop_all(self) -> int:
        devices, self._playing = list(self._playing), set()
        for device in devices:
            device.close()
        return len(devices)

    async def _close_after(self, device: miniaudio.PlaybackDevice, seconds: float) -> None:
        await asyncio.sleep(seconds)
        if device in self._playing:
            self._playing.discard(device)
            device.close()


def decode(path: Path, volume: float = 1.0) -> array.array:
    """The file as 16-bit stereo samples at 48 kHz, scaled to volume (0..1)."""
    if not Path(path).is_file():
        raise FileNotFoundError(f"no sound file {path}")
    samples = miniaudio.decode_file(str(path), nchannels=CHANNELS, sample_rate=RATE).samples
    volume = min(max(float(volume), 0.0), 1.0)
    if volume != 1.0:
        samples = array.array("h", (int(s * volume) for s in samples))
    return samples


def tone(hertz: float, seconds: float, volume: float) -> array.array:
    """A sine tone as 16-bit stereo samples at 48 kHz, faded in and out (no click)."""
    frames, fade = int(RATE * seconds), int(RATE * 0.02)
    out = array.array("h")
    for i in range(frames):
        edge = min(1.0, i / fade, (frames - i) / fade)
        value = int(32767 * volume * edge * math.sin(2 * math.pi * hertz * i / RATE))
        out.extend((value, value))
    return out


def _chunks(samples: array.array):
    """miniaudio's generator protocol: it sends how many frames it wants, we yield them (then silence)."""
    position = 0
    frames = yield b""
    while True:
        end = position + frames * CHANNELS
        chunk = samples[position:end]
        position = end
        frames = yield chunk if len(chunk) else array.array("h", bytes(frames * CHANNELS * 2))
