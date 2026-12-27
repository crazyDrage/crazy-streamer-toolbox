from typing import Any

from streamer_toolbox.connections.obs.animation.obs_animator import ObsAnimator
from streamer_toolbox.connections.obs.boxes.obs_animation_box import (FROM_HINT, SMOOTH_HINT, WAIT_HINT,
                                                                      ObsAnimationBox, number_or)
from streamer_toolbox.connections.obs.obs_request_error import ObsRequestError
from streamer_toolbox.connections.obs.obs_requests import ObsRequests
from streamer_toolbox.core.data.box_value import to_bool


class AnimateFilterSetting(ObsAnimationBox):
    name = "animate_filter_setting"
    label = "Animate filter setting"
    help = "Changes one number setting of a source's filter over some seconds, e.g. a Color Correction's opacity " \
           "(fade out: 0) or a blur's size. The filter has to be on the source already"
    labels = {"wait": "Wait until it's done", "from_value": "From value"}
    hints = {"setting": "the setting's name inside OBS, e.g. opacity (Color Correction) or brightness; the list "
                        "shows the filter's number settings",
             "value": "the number it ends at, e.g. 0 for opacity = invisible (Color Correction counts 0 to 1)",
             "seconds": "how long it takes, e.g. 1 or 0.5", "smooth": SMOOTH_HINT, "wait": WAIT_HINT,
             "from_value": FROM_HINT}
    follows = {"setting": "filter"}
    outputs = {"value": "number"}

    def __init__(self, requests: ObsRequests, animator: ObsAnimator) -> None:
        super().__init__(requests, animator)
        self._set_options(source=self._sources_with_filters, filter=requests.filter_names, setting=self._settings)

    async def run(self, source: str, filter: str, setting: str, value: Any, seconds: float = 1.0,
                  smooth: str = "slow start and end", wait: bool = True, from_value: Any = "") -> dict[str, float]:
        setting = str(setting).strip()
        if not setting:
            raise ValueError("which setting? (setting is empty)")
        now = await self._setting_now(source, filter, setting)
        start = number_or(from_value, now, "From value")
        end = number_or(value, start, "value")
        whole = isinstance(now, int) and float(start).is_integer() and float(end).is_integer()

        async def send(values: dict[str, float]) -> None:
            await self._requests("SetSourceFilterSettings", {"sourceName": source, "filterName": filter,
                                                             "filterSettings": values})

        await self._animator.animate((source, filter, setting), {setting: start}, {setting: end}, seconds, smooth,
                                     send, to_bool(wait),
                                     shape=(lambda _name, v: round(v)) if whole else None)  # a whole-number setting
        return {"value": end}

    async def _setting_now(self, source: str, filter: str, setting: str) -> float | int:
        """The setting as the filter has it; one never changed isn't in its settings: then the filter kind's
        default. Only numbers can be animated (a yes / no or a text can't be in between)."""
        found = await self._requests("GetSourceFilter", {"sourceName": source, "filterName": filter})
        value = (found.get("filterSettings") or {}).get(setting)
        if value is None:
            try:
                defaults = await self._requests("GetSourceFilterDefaultSettings",
                                                {"filterKind": found.get("filterKind", "")})
            except ObsRequestError:
                defaults = {}
            value = (defaults.get("defaultFilterSettings") or {}).get(setting)
        if value is None:
            raise ValueError(f"{filter} on {source} has no setting {setting!r}; the list shows the ones it has")
        if _colour(setting):
            raise ValueError(f"{setting} of {filter} is a colour: OBS keeps it as one number, so it can't be animated "
                             f"as one (the colour would jump around)")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{setting} of {filter} is {value!r}, not a number, so it can't be animated")
        return value

    async def _sources_with_filters(self) -> list[str]:
        return list(await self._requests.filter_names())

    async def _settings(self, filter: str = "") -> list[str]:
        """The number settings of the first source's filter by this name (the list follows the Filter field, which
        only gives the filter's name), its defaults included."""
        for source, filters in (await self._requests.filter_names()).items():
            if filter in filters:
                found = await self._requests("GetSourceFilter", {"sourceName": source, "filterName": filter})
                defaults = await self._requests("GetSourceFilterDefaultSettings",
                                                {"filterKind": found.get("filterKind", "")})
                every = {**(defaults.get("defaultFilterSettings") or {}), **(found.get("filterSettings") or {})}
                return sorted((k for k, v in every.items()
                               if isinstance(v, (int, float)) and not isinstance(v, bool) and not _colour(k)),
                              key=str.casefold)
        return []


def _colour(setting: str) -> bool:
    """OBS keeps a colour (color_add, color_multiply, a colour source's color) as one number, alpha blue green red."""
    return "color" in setting.casefold() or "colour" in setting.casefold()
