import json
import logging
from pathlib import Path

from streamer_toolbox.core.screen.screen_window_setting import ScreenWindowSetting

log = logging.getLogger(__name__)


class ScreenWindowStore:
    """The screen windows' settings in config/screen_windows.json, a list (his 12-27: "an option to have multiple
    of this widget screens"). Before that there was one, in screen_window.json: read when the list isn't there."""

    def __init__(self, path: Path, before: Path | None = None) -> None:
        self._path = path
        self._before = before

    def load(self) -> list[ScreenWindowSetting]:
        if not self._path.exists() and self._before is not None and self._before.exists():
            one = self._read(self._before)
            return [ScreenWindowSetting.from_dict(one)] if isinstance(one, dict) else []
        found = self._read(self._path)
        return [ScreenWindowSetting.from_dict(item) for item in found if isinstance(item, dict)] \
            if isinstance(found, list) else []

    def save(self, settings: list[ScreenWindowSetting]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps([setting.to_dict() for setting in settings], indent=2), encoding="utf-8")

    @staticmethod
    def _read(path: Path):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as e:
            log.warning("can't read %s: %s", path, e)
            return None
