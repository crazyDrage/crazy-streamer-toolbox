from typing import Any

from nicegui import ui

FIXED, VARIABLE = "fixed", "variable"
DEFAULT = {"mode": VARIABLE, "fixed": 260, "min": 200, "max": 300}  # as before: 200 to 300 px (his 12-15)
LIMITS = (120, 800)  # px a box can be set to


class BoxWidth:
    """How wide the boxes in the box view are (his 12-23: "the size changes of the boxes can get annoying ... fixed:
    width, variable: width from xxx to xxx"). Kept for the toolbox (app.storage.general, like Debug); the canvas
    gets it as CSS variables (flow_boxes.css), so nothing is drawn again. A text too long for a box takes a second
    line, then ends in "…", in both."""

    @staticmethod
    def clean(setting: Any) -> dict[str, Any]:
        """The saved setting with every part there and inside the limits; the smallest never above the largest."""
        low, high = LIMITS
        given = setting if isinstance(setting, dict) else {}

        def px(key: str) -> int:
            try:
                return max(low, min(high, int(float(given.get(key, DEFAULT[key])))))
            except (TypeError, ValueError):
                return DEFAULT[key]

        smallest, largest = px("min"), px("max")
        return {"mode": FIXED if given.get("mode") == FIXED else VARIABLE, "fixed": px("fixed"),
                "min": min(smallest, largest), "max": max(smallest, largest)}

    @classmethod
    def css(cls, setting: Any) -> dict[str, str]:
        """The CSS variables for the canvas: width, smallest and largest."""
        width = cls.clean(setting)
        if width["mode"] == FIXED:
            return {"--tb-box-w": f"{width['fixed']}px", "--tb-box-min": f"{width['fixed']}px",
                    "--tb-box-max": f"{width['fixed']}px"}
        return {"--tb-box-w": "max-content", "--tb-box-min": f"{width['min']}px", "--tb-box-max": f"{width['max']}px"}

    @classmethod
    async def pick(cls, current: Any) -> dict[str, Any] | None:
        """The window: Fixed (one width) or As wide as the text (from ... to ...); None when cancelled."""
        width = cls.clean(current)
        low, high = LIMITS
        with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full gap-3"):
            ui.label("Box width").classes("text-lg font-semibold")
            mode = ui.toggle({FIXED: "Fixed", VARIABLE: "As wide as the text"}, value=width["mode"]) \
                .props("no-caps unelevated toggle-color=primary")
            with ui.column().classes("w-full gap-1") as fixed_part:
                fixed = ui.number("Width (px)", value=width["fixed"], min=low, max=high, precision=0) \
                    .props("outlined dense").classes("w-40")
                ui.label("Every box this wide: the boxes never change size.").classes("text-xs opacity-70")
            with ui.column().classes("w-full gap-1") as variable_part:
                with ui.row().classes("items-center gap-2"):
                    smallest = ui.number("From (px)", value=width["min"], min=low, max=high, precision=0) \
                        .props("outlined dense").classes("w-32")
                    largest = ui.number("To (px)", value=width["max"], min=low, max=high, precision=0) \
                        .props("outlined dense").classes("w-32")
                ui.label("A box grows with its texts between these. Same numbers = fixed.") \
                    .classes("text-xs opacity-70")
            fixed_part.bind_visibility_from(mode, "value", backward=lambda m: m == FIXED)
            variable_part.bind_visibility_from(mode, "value", backward=lambda m: m == VARIABLE)
            ui.label("A text too long for its box takes a second line, then ends in …").classes("text-xs opacity-60")
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Default", on_click=lambda: dialog.submit(dict(DEFAULT))).props("flat no-caps") \
                    .tooltip("200 to 300 px, as wide as the text")
                ui.button("Cancel", on_click=lambda: dialog.submit(None)).props("flat no-caps")
                ui.button("OK", on_click=lambda: dialog.submit({
                    "mode": mode.value, "fixed": fixed.value, "min": smallest.value, "max": largest.value})) \
                    .props("unelevated no-caps")
        result = await dialog
        dialog.delete()
        return None if result is None else cls.clean(result)
