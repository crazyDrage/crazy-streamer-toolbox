from dataclasses import asdict, dataclass, fields, replace
from typing import Any


@dataclass(frozen=True)
class ScreenWindowSetting:
    """The widget over one whole monitor (his 12-27: "an click thru window over one whole monitor ... reading
    chat and similar, and still play a game"). widget: its name; monitor: the monitor's device name ("" = the
    main one); fit: the widget's canvas stretched to the monitor's width; visible: how much it shows, 10-100 %;
    click_through: clicks go to what is behind it; hide_from_capture: screenshots, OBS and screen sharing see
    what is behind it; open_at_start: opens when the toolbox starts; key_show / key_click: the keys (as the
    Keyboard connection names them) that show/hide it and switch click-through on/off for a moment."""

    widget: str = ""
    monitor: str = ""
    fit: bool = True
    visible: int = 100
    click_through: bool = True
    hide_from_capture: bool = False
    open_at_start: bool = False
    key_show: str = ""
    key_click: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> "ScreenWindowSetting":
        """What the file had, anything odd left at its default."""
        if not isinstance(data, dict):
            return cls()
        known = {}
        for field in fields(cls):
            value = data.get(field.name, field.default)
            if isinstance(field.default, bool):
                known[field.name] = value if isinstance(value, bool) else field.default
            elif isinstance(field.default, int):
                known[field.name] = value if isinstance(value, int) and not isinstance(value, bool) \
                    else field.default
            else:
                known[field.name] = str(value).strip() if isinstance(value, str) else field.default
        return cls(**known).checked()

    def checked(self) -> "ScreenWindowSetting":
        return replace(self, visible=max(10, min(int(self.visible), 100)))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def with_(self, **changes: Any) -> "ScreenWindowSetting":
        return replace(self, **changes).checked()

    def keys(self) -> set[str]:
        """The hotkeys that are set."""
        return {key for key in (self.key_show, self.key_click) if key}
