from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.interfaces.sound_player import SoundPlayer
from streamer_toolbox.core.interfaces.system_sounds import SystemSounds
from streamer_toolbox.core.media.boxes.play_sound import PlaySound
from streamer_toolbox.core.media.boxes.play_system_sound import SYSTEM_SOUNDS, PlaySystemSound
from streamer_toolbox.core.media.boxes.sound_shared import SOUND_TYPES
from streamer_toolbox.core.media.boxes.stop_all_sounds import StopAllSounds


class SoundActions:
    """The Sound boxes: play a file (like SAMMI's Play Sound), stop everything. `folder` is where the file
    list in the editor comes from (his stream sounds); any full path works too. `system`: the operating system's
    own sounds (Play system sound)."""

    def __init__(self, player: SoundPlayer, folder: Path | None = None, system: SystemSounds | None = None) -> None:
        self._player = player
        self._folder = folder
        self._system = system

    def add_to(self, actions: ActionRegistry) -> None:
        boxes = [PlaySound(self), StopAllSounds(self._player)]
        if self._system is not None:
            boxes.insert(1, PlaySystemSound(self))
        for box in boxes:
            actions.add_box(box, "sound")

    async def play(self, file: str, volume: float = 1.0, wait: bool = False) -> float:
        path = Path(file)
        if not path.is_absolute() and self._folder is not None:
            path = self._folder / path
        return round(await self._player.play(path, float(volume), bool(wait)), 2)

    async def play_system(self, sound: str, volume: float = 1.0, wait: bool = False) -> float:
        """A system sound by the name Windows' sound settings show (case ignored) or by its event name."""
        wanted = str(sound or "").strip() or "Default Beep"
        event = next((e for name, e in SYSTEM_SOUNDS.items() if name.casefold() == wanted.casefold()), wanted)
        path = self._system.file(event) if self._system is not None else None
        if path is None:
            raise ValueError(f"no sound is set for {wanted!r} in Windows' sound settings (Control Panel → Sound → "
                             "Sounds), or there is no such sound")
        if not path.is_file():
            raise FileNotFoundError(f"the sound for {wanted!r} is missing: {path}")
        return round(await self._player.play(path, float(volume), bool(wait)), 2)

    async def files(self) -> list[str]:
        if self._folder is None or not self._folder.is_dir():
            return []
        return sorted(str(p.relative_to(self._folder)) for p in self._folder.rglob("*")
                      if p.suffix.casefold() in SOUND_TYPES)
